### OpenERZ Python API

This wrapper allows you to interact with the OpenERZ API using Python code.

For more information about the API itself see: [http://openerz.metaodi.ch/documentation](http://openerz.metaodi.ch/documentation) and [https://github.com/metaodi/openerz](https://github.com/metaodi/openerz)

#### Usage example

A ready-to-run example can also be found in the `examples` directory.

```
from openerz_api.main import OpenERZConnector

ZIP = 8001
WASTE = "paper"

# initialize the connector given zip code and waste type
connector = OpenERZConnector(zip_code=ZIP, waste_type=WASTE)

# retrieve the next pick-up date within a period of choice
next_pickup = connector.find_next_pickup(day_offset=15)

# list recycling stations matching a filter
stations = OpenERZConnector.list_stations(region="zurich", materials=["glass"])
```

#### Errors

Each request uses a connect and read timeout of `OpenERZConnector.REQUEST_TIMEOUT` seconds (10 by default, passed to `requests` as `timeout`).
When a request fails, the connector raises an `OpenERZError`:

- `OpenERZConnectionError` if the API cannot be reached or does not answer in time.
- `OpenERZResponseError` if the API returns an error status or an invalid response.

`find_next_pickup` returns `None` when there is no pickup in the requested period, or when the next pickup returned by the API does not match the configured zip, region, area, or waste type.

```
from openerz_api.main import OpenERZConnector, OpenERZError

try:
    next_pickup = connector.find_next_pickup(day_offset=15)
except OpenERZError as err:
    print(f"Could not get the next pickup: {err}")
```
