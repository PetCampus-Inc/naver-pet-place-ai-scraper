from typing import List

def merge_dict_lists(key, base_list, additional_list) -> List[dict]:
    """
    키를 기준으로 두 딕셔너리 리스트를 병합하는 함수
    
    Args:
        key: 병합 기준이 되는 키
        base_list: 기본 딕셔너리 리스트
        additional_list: 추가할 딕셔너리 리스트
        
    Returns:
        list: 병합된 딕셔너리 리스트
    """
    def _is_empty(value):
        # 0과 False는 의미 있는 값이므로 빈 값으로 취급하지 않는다.
        return value is None or value == '' or value == [] or value == {}

    # 입력 딕셔너리를 직접 수정하지 않도록 복사해서 저장
    result_dict = {item[key]: dict(item) for item in base_list if key in item}

    for item in additional_list:
        if key not in item:
            continue
        if item[key] in result_dict:
            existing = result_dict[item[key]]
            for field, value in item.items():
                # 상세 단계의 빈 값이 목록 단계에서 수집한 값을 지우지 않게 한다.
                if _is_empty(value) and not _is_empty(existing.get(field)):
                    continue
                existing[field] = value
        else:
            result_dict[item[key]] = dict(item)

    return list(result_dict.values())

def pick_fields(dict, keys):
    """
    딕셔너리에서 특정 키들만 선택하여 새로운 딕셔너리를 반환하는 함수

    Args:
        `dict`: 타겟 딕셔너리
        `keys`: 선택할 키들

    Returns:
        `dict`: 선택된 키들만 포함하는 새로운 딕셔너리
    """
    return {k: dict[k] for k in keys if k in dict}

def omit_fields(dict, keys):
    """
    딕셔너리에서 특정 키들을 제외하고 새로운 딕셔너리를 반환하는 함수

    Args:
        `dict`: 타겟 딕셔너리
        `keys`: 제외할 키들

    Returns:
    """
    return {k: dict[k] for k in dict if k not in keys}