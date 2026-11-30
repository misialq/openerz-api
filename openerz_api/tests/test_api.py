from datetime import datetime
from unittest.mock import patch

import pytest
from requests.exceptions import RequestException
from testfixtures import LogCapture
from openerz_api.main import (
    OpenERZConnectionError,
    OpenERZConnector,
    OpenERZResponseError,
)

MOCK_DATETIME = datetime(
    year=2019, month=12, day=10, hour=11, minute=15, second=0, microsecond=0
)


class MockAPIResponse:
    """Provide fake response from the OpenERZ API."""

    def __init__(self, is_ok, status_code, json_data):
        """Initialize all the values."""
        self.ok = is_ok
        self.status_code = status_code
        self.json_data = json_data

    def json(self):
        """Return response data."""
        return self.json_data


def setup_method():
    """Set up things to be run when tests are started."""
    return MOCK_DATETIME, 1234, "glass"


def assertDictEqual(dict1, dict2):
    assert len(dict1) == len(dict2)
    for key in dict1.keys():
        assert dict1[key] == dict2[key]


def test_init():
    """Test whether all values initialized properly."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime

        test_openerz = OpenERZConnector(zip_code, waste_type)

        assert test_openerz.zip == 1234
        assert test_openerz.area is None
        assert test_openerz.waste_type == "glass"
        assert test_openerz.start_date == mock_datetime
        assert test_openerz.end_date is None
        assert test_openerz.last_api_response is None


def test_init_raises_when_zip_and_region_missing():
    """Test init validation when both zip and region are missing."""
    with pytest.raises(ValueError, match="Either zip_code or region must be provided."):
        OpenERZConnector(waste_type="glass")


def test_init_raises_when_waste_type_missing():
    """Test init validation when waste type is missing."""
    with pytest.raises(ValueError, match="Waste type must be provided."):
        OpenERZConnector(zip_code=1234)


def test_init_accepts_region_without_zip():
    """Test init accepts region-only configuration."""
    mock_datetime, _, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime

        test_openerz = OpenERZConnector(region="region_1", waste_type=waste_type)

        assert test_openerz.zip is None
        assert test_openerz.region == "region_1"
        assert test_openerz.area is None
        assert test_openerz.waste_type == waste_type


def test_init_accepts_area_and_normalizes_case():
    """Test init accepts area and normalizes it for API requests."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime

        test_openerz = OpenERZConnector(
            zip_code=zip_code, waste_type=waste_type, area="A"
        )

        assert test_openerz.zip == zip_code
        assert test_openerz.area == "a"
        assert test_openerz.waste_type == waste_type


def test_sensor_update_start_date():
    """Test whether start date is updated correctly."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime
        test_openerz = OpenERZConnector(zip_code, waste_type)

        patched_time.now.return_value = mock_datetime.replace(day=11)
        test_openerz.update_start_date()

        expected_start_date = datetime(
            year=2019, month=12, day=11, hour=11, minute=15, second=0, microsecond=0
        )
        assert test_openerz.start_date == expected_start_date


def test_sensor_find_end_date():
    """Test whether end date is correctly set."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime
        test_openerz = OpenERZConnector(zip_code, waste_type)

        test_openerz.find_end_date()

        expected_end_date = datetime(
            year=2020, month=1, day=10, hour=11, minute=15, second=0, microsecond=0
        )
        assert test_openerz.end_date == expected_end_date


def test_sensor_make_api_request():
    """Test making API requests."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.requests") as patched_requests:
        patched_requests.get.return_value = {}
        with patch("openerz_api.main.datetime") as patched_time:
            patched_time.now.return_value = mock_datetime
            test_openerz = OpenERZConnector(zip_code, waste_type)
            test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)
            test_openerz.make_api_request()

            expected_headers = {"accept": "application/json"}
            expected_url = "https://openerz.metaodi.ch/api/calendar.json"
            expected_payload = {
                "zip": 1234,
                "region": None,
                "area": None,
                "types": "glass",
                "start": "2019-12-10",
                "end": "2020-01-10",
                "offset": 0,
                "limit": 1,
                "lang": "en",
                "sort": "date",
            }
            used_args, used_kwargs = patched_requests.get.call_args_list[0]
            assert used_args[0] == expected_url
            assertDictEqual(used_kwargs["headers"], expected_headers)
            assertDictEqual(used_kwargs["params"], expected_payload)
            assert used_kwargs["timeout"] == 10


def test_sensor_make_api_request_region_only():
    """Test making API requests when only region is configured."""
    mock_datetime, _, waste_type = setup_method()
    with patch("openerz_api.main.requests") as patched_requests:
        patched_requests.get.return_value = {}
        with patch("openerz_api.main.datetime") as patched_time:
            patched_time.now.return_value = mock_datetime
            test_openerz = OpenERZConnector(region="region_1", waste_type=waste_type)
            test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)
            test_openerz.make_api_request()

            expected_payload = {
                "zip": None,
                "region": "region_1",
                "area": None,
                "types": "glass",
                "start": "2019-12-10",
                "end": "2020-01-10",
                "offset": 0,
                "limit": 1,
                "lang": "en",
                "sort": "date",
            }
            _, used_kwargs = patched_requests.get.call_args_list[0]
            assertDictEqual(used_kwargs["params"], expected_payload)


def test_sensor_make_api_request_with_area():
    """Test making API requests when area is configured."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.requests") as patched_requests:
        patched_requests.get.return_value = {}
        with patch("openerz_api.main.datetime") as patched_time:
            patched_time.now.return_value = mock_datetime
            test_openerz = OpenERZConnector(
                zip_code=zip_code, waste_type=waste_type, area="B"
            )
            test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)
            test_openerz.make_api_request()

            expected_payload = {
                "zip": 1234,
                "region": None,
                "area": "b",
                "types": "glass",
                "start": "2019-12-10",
                "end": "2020-01-10",
                "offset": 0,
                "limit": 1,
                "lang": "en",
                "sort": "date",
            }
            _, used_kwargs = patched_requests.get.call_args_list[0]
            assertDictEqual(used_kwargs["params"], expected_payload)


def test_sensor_make_api_request_connection_error():
    """Test a failed request raises and leaves no earlier response behind."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.requests.get") as patched_get:
        patched_get.side_effect = RequestException("Connection timed out")
        with patch("openerz_api.main.datetime") as patched_time:
            patched_time.now.return_value = mock_datetime
            test_openerz = OpenERZConnector(zip_code, waste_type)
            test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)
            test_openerz.last_api_response = MockAPIResponse(True, 200, {})
            with pytest.raises(
                OpenERZConnectionError,
                match="Request to OpenERZ failed: Connection timed out",
            ):
                test_openerz.make_api_request()
            assert test_openerz.last_api_response is None


def test_find_next_pickup_connection_error():
    """Test find_next_pickup raises when the request fails."""
    with patch("openerz_api.main.requests.get") as patched_get:
        patched_get.side_effect = RequestException("Connection timed out")
        test_openerz = OpenERZConnector(1234, "glass")
        with pytest.raises(OpenERZConnectionError):
            test_openerz.find_next_pickup()


def test_list_types():
    """Test listing waste types."""
    with patch("openerz_api.main.requests") as patched_requests:
        patched_requests.get.return_value = MockAPIResponse(
            True,
            200,
            {"_metadata": {"total_count": 2}, "result": ["glass", "paper"]},
        )

        types = OpenERZConnector.list_types()

        expected_headers = {"accept": "application/json"}
        expected_url = "https://openerz.metaodi.ch/api/parameter/types"
        used_args, used_kwargs = patched_requests.get.call_args_list[0]
        assert types == ["glass", "paper"]
        assert used_args[0] == expected_url
        assertDictEqual(used_kwargs["headers"], expected_headers)
        assert used_kwargs["params"] is None


def test_list_types_with_region():
    """Test listing waste types for a region."""
    with patch("openerz_api.main.requests") as patched_requests:
        patched_requests.get.return_value = MockAPIResponse(
            True,
            200,
            {"_metadata": {"total_count": 2}, "result": ["paper", "waste"]},
        )

        types = OpenERZConnector.list_types(region="zurich")

        used_args, used_kwargs = patched_requests.get.call_args_list[0]
        assert types == ["paper", "waste"]
        assert used_args[0] == "https://openerz.metaodi.ch/api/parameter/types"
        assertDictEqual(used_kwargs["params"], {"region": "zurich"})


def test_list_types_not_ok():
    """Test an erroneous parameter endpoint response raises."""
    with patch("openerz_api.main.requests.get") as patched_get:
        patched_get.return_value = MockAPIResponse(False, 404, {"result": []})

        with pytest.raises(
            OpenERZResponseError,
            match="Request to OpenERZ parameter endpoint types was not successful. "
            "Status code: 404",
        ):
            OpenERZConnector.list_types()


def test_list_types_connection_error():
    """Test a parameter endpoint connection error raises."""
    with patch("openerz_api.main.requests.get") as patched_get:
        patched_get.side_effect = RequestException("Connection timed out")

        with pytest.raises(
            OpenERZConnectionError,
            match="Request to OpenERZ parameter endpoint types failed: "
            "Connection timed out",
        ):
            OpenERZConnector.list_types()


def test_list_types_invalid_json():
    """Test a parameter endpoint response that is not JSON raises."""

    class InvalidJSONResponse(MockAPIResponse):
        def json(self):
            raise ValueError("Expecting value: line 1 column 1 (char 0)")

    with patch("openerz_api.main.requests.get") as patched_get:
        patched_get.return_value = InvalidJSONResponse(True, 200, None)

        with pytest.raises(
            OpenERZResponseError,
            match="Invalid response from OpenERZ parameter endpoint types",
        ):
            OpenERZConnector.list_types()


def test_fetch_json_result_timeout():
    """Test requests to the endpoints use the request timeout."""
    with patch("openerz_api.main.requests.get") as patched_get:
        patched_get.return_value = MockAPIResponse(True, 200, {"result": []})

        OpenERZConnector.list_regions()

        assert patched_get.call_args.kwargs["timeout"] == 10


def test_list_regions():
    """Test listing available regions."""
    with patch("openerz_api.main.requests") as patched_requests:
        patched_requests.get.return_value = MockAPIResponse(
            True,
            200,
            {"_metadata": {"total_count": 2}, "result": ["zurich", "winterthur"]},
        )

        regions = OpenERZConnector.list_regions()

        expected_headers = {"accept": "application/json"}
        expected_url = "https://openerz.metaodi.ch/api/parameter/regions"
        used_args, used_kwargs = patched_requests.get.call_args_list[0]
        assert regions == ["zurich", "winterthur"]
        assert used_args[0] == expected_url
        assertDictEqual(used_kwargs["headers"], expected_headers)
        assert used_kwargs["params"] is None


def test_list_regions_not_ok():
    """Test an erroneous regions response raises."""
    with patch("openerz_api.main.requests.get") as patched_get:
        patched_get.return_value = MockAPIResponse(False, 500, {"result": []})

        with pytest.raises(
            OpenERZResponseError,
            match="Request to OpenERZ parameter endpoint regions was not "
            "successful. Status code: 500",
        ):
            OpenERZConnector.list_regions()


def test_list_areas():
    """Test listing available areas."""
    with patch("openerz_api.main.requests") as patched_requests:
        patched_requests.get.return_value = MockAPIResponse(
            True,
            200,
            {
                "_metadata": {"total_count": 2},
                "result": [
                    {"region": "zurich", "area": "a"},
                    {"region": "zurich", "area": "b"},
                ],
            },
        )

        areas = OpenERZConnector.list_areas()

        expected_headers = {"accept": "application/json"}
        expected_url = "https://openerz.metaodi.ch/api/parameter/areas"
        used_args, used_kwargs = patched_requests.get.call_args_list[0]
        assert areas == [
            {"region": "zurich", "area": "a"},
            {"region": "zurich", "area": "b"},
        ]
        assert used_args[0] == expected_url
        assertDictEqual(used_kwargs["headers"], expected_headers)
        assert used_kwargs["params"] is None


def test_list_areas_with_region():
    """Test listing areas for a region."""
    with patch("openerz_api.main.requests") as patched_requests:
        patched_requests.get.return_value = MockAPIResponse(
            True,
            200,
            {
                "_metadata": {"total_count": 1},
                "result": [{"region": "zurich", "area": "a"}],
            },
        )

        areas = OpenERZConnector.list_areas(region="zurich")

        used_args, used_kwargs = patched_requests.get.call_args_list[0]
        assert areas == [{"region": "zurich", "area": "a"}]
        assert used_args[0] == "https://openerz.metaodi.ch/api/parameter/areas"
        assertDictEqual(used_kwargs["params"], {"region": "zurich"})


def test_list_areas_not_ok():
    """Test an erroneous areas response raises."""
    with patch("openerz_api.main.requests.get") as patched_get:
        patched_get.return_value = MockAPIResponse(False, 404, {"result": []})

        with pytest.raises(
            OpenERZResponseError,
            match="Request to OpenERZ parameter endpoint areas was not successful. "
            "Status code: 404",
        ):
            OpenERZConnector.list_areas()


def test_list_stations():
    """Test listing stations."""
    with patch("openerz_api.main.requests") as patched_requests:
        patched_requests.get.return_value = MockAPIResponse(
            True,
            200,
            {
                "_metadata": {"total_count": 1},
                "result": [
                    {
                        "zip": 8001,
                        "name": "Central",
                        "kind": {"glass": True, "oil": False},
                        "region": "zurich",
                        "description": "Main station",
                    }
                ],
            },
        )

        stations = OpenERZConnector.list_stations()

        expected_headers = {"accept": "application/json"}
        expected_url = "https://openerz.metaodi.ch/api/stations.json"
        used_args, used_kwargs = patched_requests.get.call_args_list[0]
        assert stations == [
            {
                "zip": 8001,
                "name": "Central",
                "kind": {"glass": True, "oil": False},
                "region": "zurich",
                "description": "Main station",
            }
        ]
        assert used_args[0] == expected_url
        assertDictEqual(used_kwargs["headers"], expected_headers)
        assert used_kwargs["params"] is None


def test_list_stations_with_filters():
    """Test listing stations with query filters."""
    with patch("openerz_api.main.requests") as patched_requests:
        patched_requests.get.return_value = MockAPIResponse(
            True,
            200,
            {"_metadata": {"total_count": 1}, "result": []},
        )

        OpenERZConnector.list_stations(
            region="zurich",
            zip_code=8001,
            name="central",
            materials=["Glass", "metal"],
            sort="name:desc",
            offset=10,
            limit=25,
        )

        _, used_kwargs = patched_requests.get.call_args_list[0]
        assertDictEqual(
            used_kwargs["params"],
            {
                "region": "zurich",
                "zip": 8001,
                "name": "central",
                "glass": True,
                "metal": True,
                "sort": "name:desc",
                "offset": 10,
                "limit": 25,
            },
        )


def test_list_stations_with_invalid_material():
    """Test listing stations rejects unsupported material filters."""
    with pytest.raises(ValueError, match="Unsupported station materials: batteries"):
        OpenERZConnector.list_stations(materials=["batteries"])


def test_list_stations_not_ok():
    """Test an erroneous stations response raises."""
    with patch("openerz_api.main.requests.get") as patched_get:
        patched_get.return_value = MockAPIResponse(False, 404, {"result": []})

        with pytest.raises(
            OpenERZResponseError,
            match="Request to OpenERZ stations endpoint was not successful. "
            "Status code: 404",
        ):
            OpenERZConnector.list_stations()


def test_list_stations_connection_error():
    """Test a stations endpoint connection error raises."""
    with patch("openerz_api.main.requests.get") as patched_get:
        patched_get.side_effect = RequestException("Connection timed out")

        with pytest.raises(
            OpenERZConnectionError,
            match="Request to OpenERZ stations endpoint failed: Connection timed out",
        ):
            OpenERZConnector.list_stations()


def test_sensor_parse_api_response_ok():
    """Test whether API response is parsed correctly."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime
        test_openerz = OpenERZConnector(zip_code, waste_type)
        test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)

        response_data = {
            "_metadata": {"total_count": 1},
            "result": [{"zip": 1234, "waste_type": "glass", "date": "2020-01-10"}],
        }
        test_openerz.last_api_response = MockAPIResponse(True, 200, response_data)

        test_pickup_date = test_openerz.parse_api_response()
        assert test_pickup_date == "2020-01-10"


def test_sensor_parse_api_response_ok_region_match():
    """Test whether API response is parsed correctly using region match."""
    mock_datetime, _, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime
        test_openerz = OpenERZConnector(region="region_1", waste_type=waste_type)
        test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)

        response_data = {
            "_metadata": {"total_count": 1},
            "result": [
                {
                    "zip": 9999,
                    "region": "region_1",
                    "waste_type": "glass",
                    "date": "2020-01-10",
                }
            ],
        }
        test_openerz.last_api_response = MockAPIResponse(True, 200, response_data)

        test_pickup_date = test_openerz.parse_api_response()
        assert test_pickup_date == "2020-01-10"


def test_sensor_parse_api_response_ok_area_match():
    """Test whether API response is parsed correctly using area match."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime
        test_openerz = OpenERZConnector(zip_code, waste_type, area="a")
        test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)

        response_data = {
            "_metadata": {"total_count": 1},
            "result": [
                {
                    "zip": 1234,
                    "area": "a",
                    "waste_type": "glass",
                    "date": "2020-01-10",
                }
            ],
        }
        test_openerz.last_api_response = MockAPIResponse(True, 200, response_data)

        test_pickup_date = test_openerz.parse_api_response()
        assert test_pickup_date == "2020-01-10"


def test_sensor_parse_api_response_no_data():
    """Test whether API response is parsed correctly when no data returned."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime
        test_openerz = OpenERZConnector(zip_code, waste_type)
        test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)

        response_data = {"_metadata": {"total_count": 0}, "result": []}

        with LogCapture() as captured_logs:
            test_openerz.last_api_response = MockAPIResponse(True, 200, response_data)

            test_pickup_date = test_openerz.parse_api_response()
            assert test_pickup_date is None
            captured_logs.check_present(
                (
                    "openerz_api.main",
                    "WARNING",
                    "Request to OpenERZ returned no results.",
                )
            )


def test_sensor_parse_api_response_wrong_zip():
    """Test handling unexpected zip in API response."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime
        test_openerz = OpenERZConnector(zip_code, waste_type)
        test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)

        response_data = {
            "_metadata": {"total_count": 1},
            "result": [
                {"zip": 1235, "type": "glass", "region": None, "date": "2020-01-10"}
            ],
        }

        with LogCapture() as captured_logs:
            test_openerz.last_api_response = MockAPIResponse(True, 200, response_data)

            test_pickup_date = test_openerz.parse_api_response()
            assert test_pickup_date is None
            captured_logs.check_present(
                (
                    "openerz_api.main",
                    "WARNING",
                    "Either zip, region, area or waste type does not match the ones "
                    "specified in the configuration.",
                )
            )


def test_sensor_parse_api_response_wrong_type():
    """Test handling unexpected waste type in API response."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime
        test_openerz = OpenERZConnector(zip_code, waste_type)
        test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)

        response_data = {
            "_metadata": {"total_count": 1},
            "result": [{"zip": 1234, "waste_type": "metal", "date": "2020-01-10"}],
        }

        with LogCapture() as captured_logs:
            test_openerz.last_api_response = MockAPIResponse(True, 200, response_data)

            test_pickup_date = test_openerz.parse_api_response()
            assert test_pickup_date is None
            captured_logs.check_present(
                (
                    "openerz_api.main",
                    "WARNING",
                    "Either zip, region, area or waste type does not match the ones "
                    "specified in the configuration.",
                )
            )


def test_sensor_parse_api_response_wrong_region():
    """Test handling unexpected region in API response."""
    mock_datetime, _, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime
        test_openerz = OpenERZConnector(region="region_1", waste_type=waste_type)
        test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)

        response_data = {
            "_metadata": {"total_count": 1},
            "result": [
                {
                    "zip": 1234,
                    "region": "region_2",
                    "waste_type": "glass",
                    "date": "2020-01-10",
                }
            ],
        }

        with LogCapture() as captured_logs:
            test_openerz.last_api_response = MockAPIResponse(True, 200, response_data)

            test_pickup_date = test_openerz.parse_api_response()
            assert test_pickup_date is None
            captured_logs.check_present(
                (
                    "openerz_api.main",
                    "WARNING",
                    "Either zip, region, area or waste type does not match the ones "
                    "specified in the configuration.",
                )
            )


def test_sensor_parse_api_response_wrong_area():
    """Test handling unexpected area in API response."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime
        test_openerz = OpenERZConnector(zip_code, waste_type, area="a")
        test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)

        response_data = {
            "_metadata": {"total_count": 1},
            "result": [
                {
                    "zip": 1234,
                    "area": "b",
                    "waste_type": "glass",
                    "date": "2020-01-10",
                }
            ],
        }

        with LogCapture() as captured_logs:
            test_openerz.last_api_response = MockAPIResponse(True, 200, response_data)

            test_pickup_date = test_openerz.parse_api_response()
            assert test_pickup_date is None
            captured_logs.check_present(
                (
                    "openerz_api.main",
                    "WARNING",
                    "Either zip, region, area or waste type does not match the ones "
                    "specified in the configuration.",
                )
            )


def test_sensor_parse_api_response_not_ok():
    """Test an erroneous API response raises."""
    mock_datetime, zip_code, waste_type = setup_method()
    with patch("openerz_api.main.datetime") as patched_time:
        patched_time.now.return_value = mock_datetime
        test_openerz = OpenERZConnector(zip_code, waste_type)
        test_openerz.end_date = mock_datetime.replace(year=2020, month=1, day=10)
        test_openerz.last_api_response = MockAPIResponse(False, 404, {"result": [{}]})

        with pytest.raises(
            OpenERZResponseError,
            match="Last request to OpenERZ was not successful. Status code: 404",
        ):
            test_openerz.parse_api_response()


def test_sensor_parse_api_response_invalid_json():
    """Test an API response that is not JSON raises."""

    class InvalidJSONResponse(MockAPIResponse):
        def json(self):
            raise ValueError("Expecting value: line 1 column 1 (char 0)")

    test_openerz = OpenERZConnector(1234, "glass")
    test_openerz.last_api_response = InvalidJSONResponse(True, 200, None)

    with pytest.raises(OpenERZResponseError, match="Invalid response from OpenERZ"):
        test_openerz.parse_api_response()
