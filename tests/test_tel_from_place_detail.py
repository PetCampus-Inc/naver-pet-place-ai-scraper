import unittest

from lib.scrapper.naver_place_parser import NaverPlaceParser
from utils.dict_utils import merge_dict_lists


def make_apollo(detail_base):
    return {
        "ROOT_QUERY": {
            "placeDetail({})": {
                "base": {"__ref": "PlaceDetailBase:1"},
                "menuImages": [],
                "newBusinessHours": [],
                "menus": [],
                "fsasReviews": {"total": 0},
                "description": "",
                "informationTab": {"keywordList": [], "parkingInfo": None},
            }
        },
        "PlaceDetailBase:1": {"id": "123", "conveniences": [], **detail_base},
    }


class TelFromPlaceDetailTest(unittest.TestCase):
    def test_detail_phone_is_extracted(self):
        parsed = NaverPlaceParser().parse(make_apollo({"phone": "010-0000-0000"}))
        self.assertEqual(parsed["tel"], "010-0000-0000")

    def test_virtual_phone_fallback(self):
        parsed = NaverPlaceParser().parse(
            make_apollo({"phone": "", "virtualPhone": "0507-0000-0000"})
        )
        self.assertEqual(parsed["tel"], "0507-0000-0000")

    def test_phone_preferred_over_virtual_phone(self):
        parsed = NaverPlaceParser().parse(
            make_apollo({"phone": "010-0000-0000", "virtualPhone": "0507-0000-0000"})
        )
        self.assertEqual(parsed["tel"], "010-0000-0000")

    def test_empty_detail_tel_does_not_erase_list_tel(self):
        merged = merge_dict_lists(
            "id",
            [{"id": 123, "tel": "031-000-0000"}],
            [{"id": 123, "tel": ""}],
        )
        self.assertEqual(merged[0]["tel"], "031-000-0000")

    def test_detail_tel_fills_empty_list_tel(self):
        merged = merge_dict_lists(
            "id",
            [{"id": 123, "tel": ""}],
            [{"id": 123, "tel": "010-0000-0000"}],
        )
        self.assertEqual(merged[0]["tel"], "010-0000-0000")

    def test_zero_and_false_still_overwrite(self):
        merged = merge_dict_lists(
            "id",
            [{"id": 123, "count": 3, "parking": True}],
            [{"id": 123, "count": 0, "parking": False}],
        )
        self.assertEqual(merged[0]["count"], 0)
        self.assertEqual(merged[0]["parking"], False)


if __name__ == "__main__":
    unittest.main()
