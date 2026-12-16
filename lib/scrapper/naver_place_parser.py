from lib.logger import get_logger
from utils.find_by_prefix import find_by_prefix

log = get_logger(__name__)

class NaverPlaceParser:
    def __init__(self):
        self.apollo_data = None
        self.detail_data = None

    def parse(self, apollo_data: dict):
        self.apollo_data = apollo_data
        self.detail_data = self._get_detail()

        return {
            # 플레이스 ID
            "id": int(self._get_detail_base().get('id', '')),
            # 전화번호 (목록 응답에서 010 번호가 숨겨지는 경우 상세 데이터로 보완)
            "tel": self._parse_tel(),

            # 가격표 이미지
            "menu_image_urls": self._parse_menu_images(),
            # 영업 시간
            "business_hours": self._parse_business_hours(), 
            # 메뉴 (가격표)
            "menus": self._parse_menus(),
            # 리뷰 수
            "review_counts": self._parse_review_counts(),
            # 링크
            "links": self._parse_links(),

            # 소개
            "description": self._parse_description(),
            # 대표 키워드
            "keywords": self._parse_keywords(),
            # 편의시설 및 서비스
            "conveniences": self._get_detail_base().get('conveniences', []),
            # 주차 및 발렛
            **self._parse_parking_and_valet(),
        }

    # --- Get Data ---

    def _get_detail(self):
        # ROOT_QUERY -> placeDetail({...})
        return find_by_prefix(self.apollo_data.get('ROOT_QUERY', {}), 'placeDetail')

    def _get_detail_base(self):
        # apollo_data -> placeDetailBase({...})
        detail_base_key = self.detail_data.get('base', {}).get('__ref', '')
        return self.apollo_data.get(detail_base_key, {})

    # --- Parsing ---

    def _parse_tel(self):
        """상세 데이터의 전화번호. 목록 단계와 동일하게 phone을 virtualPhone보다 우선한다."""
        detail_base = self._get_detail_base()
        for source in (detail_base, self.detail_data or {}):
            tel = source.get('phone') or source.get('virtualPhone')
            if tel:
                return tel
        return ''

    def _parse_menu_images(self):
        """[홈] 가격표 이미지"""
        return [img.get('imageUrl', '') for img in (self.detail_data.get('menuImages') or [])]

    # 영업 시간을 요일별로 가져오는 함수 (사용 X)
    def _parse_business_hours_2(self):
        """[홈] 영업 시간"""
        business_hours = []
        # 여러 매장이 있을 경우 newBusinessHours도 여러 개 있음 (예: 1층 유치원, 2층 미용실 운영 시간이 다를 경우)
        for business_hour in self.detail_data.get('newBusinessHours', []):
            hours = []

            # 영업 시간 파싱
            for hour in business_hour.get('businessHours', []):
                # 영업 시간이 있는 경우 시작 시간과 종료 시간을 반환 (예: 10:00 - 18:00)
                if hour.get('businessHours'):
                    bh = hour.get('businessHours', {})
                    value = f"{bh.get('start', '')} - {bh.get('end', '')}"
                # 영업 시간이 없는 경우 설명을 반환 (예: 휴무)
                else: value = hour.get('description', '')

                hours.append({
                    'day': hour.get('day', ''),
                    'hours': value,
                })
            business_hours.append({
                "name": business_hour.get('name', 'default') or 'default',
                "business_hours": hours,
            })
        return business_hours
    
    _DAY_ORDER = ['월', '화', '수', '목', '금', '토', '일']
    _WEEKDAYS = ['월', '화', '수', '목', '금']
    _WEEKENDS = ['토', '일']

    @staticmethod
    def _extract_day_char(day_str: str) -> str:
        """'목(5/28)', '월', '매일' 등에서 첫 한글 글자만 추출"""
        if not day_str:
            return ''
        # '매일'은 그대로
        if day_str.startswith('매일'):
            return '매일'
        # 첫 글자가 한글이면 그것만 반환
        first = day_str[0]
        return first if '월화수목금토일'.find(first) >= 0 else ''

    def _parse_business_hours(self):
        try:
            business_hours = []
            for business_hour in self.detail_data.get('newBusinessHours', []):
                days = {d: None for d in self._DAY_ORDER}
                offdays = []
                irregular_offdays = []  # 임시휴무 (정기휴무 아님)

                status_info = business_hour.get('businessStatusDescription') or {}
                description = status_info.get('description')
                regular_off_pattern = business_hour.get('comingRegularClosedDays') or None

                raw_entries = business_hour.get('businessHours') or []
                for hour in raw_entries:
                    raw_day = hour.get('day', '')
                    day = self._extract_day_char(raw_day)
                    bh = hour.get('businessHours') or {}
                    start = bh.get('start') or ''
                    end = bh.get('end') or ''
                    desc = hour.get('description', '') or ''

                    # '매일' 케이스: 전체 요일에 동일 적용
                    if day == '매일':
                        if start and end:
                            for d in self._DAY_ORDER:
                                days[d] = {'open': start, 'close': end}
                        continue

                    if day not in days:
                        continue

                    if start and end:
                        days[day] = {'open': start, 'close': end}
                    elif '정기휴무' in desc:
                        offdays.append(day)
                    elif '휴무' in desc:
                        # 단순 '휴무' = 그 주 임시휴무 (보통 day_str에 날짜 포함)
                        irregular_offdays.append(day)

                # 모든 요일이 임시휴무인 경우 = 그 주 전체가 임시 휴무 상태
                # 네이버가 정규 영업시간을 임시 마스킹한 케이스 → 별도 플래그
                temporary_closure = (
                    len(irregular_offdays) >= 6 and not offdays
                    and all(days[d] is None for d in self._DAY_ORDER)
                )

                # 24시간 영업 감지: 모든 요일이 00:00-24:00 또는 00:00-23:59
                operating_days = [d for d in self._DAY_ORDER if days[d] is not None]
                is_24h = (
                    len(operating_days) == 7
                    and all(days[d]['open'] == '00:00' and days[d]['close'] in ('24:00', '23:59') for d in operating_days)
                )

                # 하위 호환: 압축 표기 (요일별 시간이 다르면 가장 흔한 시간만 표시 — 정보 손실 있음)
                weekday_times = [f"{days[d]['open']} - {days[d]['close']}" for d in self._WEEKDAYS if days[d]]
                weekend_times = [f"{days[d]['open']} - {days[d]['close']}" for d in self._WEEKENDS if days[d]]
                weekdays = max(set(weekday_times), key=weekday_times.count) if weekday_times else None
                weekends = max(set(weekend_times), key=weekend_times.count) if weekend_times else None

                business_hours.append({
                    "name": business_hour.get('name', 'default') or 'default',
                    "description": description,
                    "is_24h": is_24h,
                    "temporary_closure": temporary_closure,
                    "regular_off_pattern": regular_off_pattern,
                    "days": days,
                    "offdays": offdays,
                    "irregular_offdays": irregular_offdays,
                    "weekdays": weekdays,   # legacy
                    "weekends": weekends,   # legacy
                })

            return business_hours

        except Exception as e:
            log.error(f"영업 시간 파싱 오류: {e}")
            raise e

    def _parse_menus(self):
        """[홈] 메뉴 (가격표)"""
        try:
            # 가격표 데이터의 key 값을 가져옴 (예: [Menu:1547862682_0, Menu:1547862682_1, ..])
            menus = self.detail_data.get('menus') or []

            # key 값을 통해 가격표 데이터를 가져옴
            result = []
            for menu in menus:
                if (menu_data := self.apollo_data.get(menu['__ref'], {})):
                    price_value = menu_data.get('price', 0)
                    # 빈 문자열이나 None인 경우 0으로 처리
                    try:
                        price = int(price_value) if price_value else 0
                    except (ValueError, TypeError):
                        price = 0
                    
                    result.append({
                        "name": menu_data.get('name', ''), 
                        "price": price
                    })
            
            return result
        except Exception as e:
            log.error(f"메뉴 파싱 오류: {e}")
            raise e

    def _parse_review_counts(self):
        """[홈] 리뷰 수"""
        try:
            return {
                "방문자리뷰": self._get_detail_base().get('visitorReviewsTotal', 0),
                "블로그리뷰": self.detail_data.get('fsasReviews', {}).get('total', 0),
            }
        except Exception as e:
            log.error(f"리뷰 수 파싱 오류: {e}")
            raise e

    def _parse_links(self):
        """[홈] 링크"""
        try:
            if not (place_detail := find_by_prefix(self.apollo_data.get('ROOT_QUERY', {}), 'placeDetail')): return []
            if not (homepages := find_by_prefix(place_detail, 'homepages')): return []

            links = homepages.get('etc', []) + ([homepages['repr']] if homepages.get('repr') else [])
            return [
                {"name": p.get('type', ''), "url": p.get('url', '')}
                for p in links
            ]
        except Exception as e:
            log.error(f"링크 파싱 오류: {e}")
            raise e

    def _parse_description(self):
        """[정보] 소개"""
        return find_by_prefix(self.detail_data, 'description')
    
    def _parse_keywords(self):
        """[정보] 대표 키워드"""
        return find_by_prefix(self.detail_data, 'informationTab').get('keywordList', [])

    def _parse_parking_and_valet(self):
        """[정보] 주차 및 발렛"""
        parking_info = find_by_prefix(self.detail_data, 'informationTab').get('parkingInfo', None)

        # 주차 정보가 없으면 주차/발렛 불가능
        if not parking_info: 
            return { "parking": False, "valet_parking": False }

        return {
            "parking": parking_info.get('basicParking') is not None,
            "valet_parking": parking_info.get('valetParking') is not None,
        }