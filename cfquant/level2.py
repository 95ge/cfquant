"""Level2 data adapters shared by the SDK and QMT bridges."""

from .protocol import dataframe_numeric_rows

L2_PERIODS = (
    "l2quote", "l2quoteaux", "l2order", "l2transaction",
    "l2transactioncount", "l2orderqueue",
)
L2_GET_PERIODS = {
    "get_l2_quote": "l2quote",
    "get_l2_order": "l2order",
    "get_l2_transaction": "l2transaction",
}
L2_THOUSAND_SUBSCRIPTIONS = ("subscribe_l2thousand", "subscribe_l2thousand_queue")
KLINE_PERIODS = (
    "1m", "5m", "15m", "30m", "60m", "1h",
    "1d", "1w", "1mon", "1q", "1hy", "1y",
)


def read_xtdata_market_data_ex(read, params, subscriptions):
    """Only read live K-lines and ticks for existing single-symbol subscriptions."""
    codes = params.get("stock_list", [])
    period = params.get("period", "1d")
    fields = params.get("field_list", [])
    options = (period, params.get("start_time", ""), params.get("end_time", ""),
               params.get("count", -1), params.get("dividend_type", "none"),
               False if period in L2_PERIODS else params.get("fill_data", True))
    if period not in KLINE_PERIODS and period not in ("tick", "3m", "10m", "2h", "2d", "3d", "4d", "5d"):
        return read(fields, codes, *options)

    # ContextInfo defaults to subscribe=True, even for an ordinary history read.
    active = {row["stock_code"] for row in subscriptions.values()
              if row.get("kind") == "quote" and row.get("internal_subscribe_id")
              and row.get("period") == period}
    if not active or not codes:
        return read(fields, codes, *options, False)
    if isinstance(codes, str):
        return read(fields, codes, *options, codes in active)

    live = [code for code in codes if code in active]
    if not live or len(live) == len(codes):
        return read(fields, codes, *options, bool(live))

    # The native flag applies to the entire call. Keep the two groups separate.
    local = [code for code in codes if code not in active]
    cached = read(fields, local, *options, False)
    current = read(fields, live, *options, True)
    result = {}
    for code in codes:
        group = current if code in active else cached
        if group is not None and code in group:
            result[code] = group[code]
    return result


def market_data_legacy_shape(result, period, field_list=None, stock_list=None):
    """Restore xtdata.get_market_data's native result layout from get_market_data_ex."""
    if result is None or not isinstance(result, dict):
        return result

    if period in KLINE_PERIODS:
        import pandas as pd

        actual_stocks = list(result)
        stocks = [code for code in (stock_list or []) if code in result]
        stocks.extend(code for code in actual_stocks if code not in stocks)

        available_fields = []
        for code in actual_stocks:
            frame = result.get(code)
            for field in getattr(frame, "columns", []):
                if field not in available_fields:
                    available_fields.append(field)
        requested_fields = field_list or []
        fields = [field for field in requested_fields if field in available_fields]
        fields.extend(field for field in available_fields if field not in fields)

        converted = {}
        for field in fields:
            series = {}
            for code in stocks:
                frame = result.get(code)
                if frame is not None and field in getattr(frame, "columns", []):
                    series[code] = frame[field]
            converted[field] = pd.DataFrame(series).T.reindex(stocks)
        return converted

    import numpy as np

    converted = {}
    for code, value in result.items():
        if hasattr(value, "to_records"):
            value = np.asarray(value.to_records(index=False))
        converted[code] = value
    return converted


def normalize_market_data_result(result, period, field_list=None, stock_list=None):
    """Normalize native K-lines to field -> stock/time DataFrame.

    None means the native layout is ambiguous and the caller must query the
    extended API instead. Never invent a timestamp for a scalar/snapshot.
    Non-K-line results keep their existing tick/Level2 contract.
    """
    if period not in KLINE_PERIODS:
        return result
    import pandas as pd

    stocks = list(dict.fromkeys(stock_list or []))
    fields = list(field_list or [])
    if isinstance(result, dict):
        if any(code in result for code in stocks):
            if not all(isinstance(frame, pd.DataFrame) for frame in result.values()):
                return None
            return market_data_legacy_shape(result, period, fields, stocks)
        # Already the xtdata field -> DataFrame layout; do not transpose twice.
        if all(isinstance(frame, pd.DataFrame) for frame in result.values()):
            return result
        return None
    if not isinstance(result, pd.DataFrame):
        return None

    columns = list(result.columns)
    if columns and all(isinstance(column, (tuple, list)) and len(column) == 2 for column in columns):
        # QMT uses (stock, field) columns. RPC can restore these as either a
        # MultiIndex or an ordinary Index of tuples; use positions for both.
        frames = {}
        for code, _ in columns:
            if code in frames:
                continue
            if stocks and code not in stocks:
                return None
            positions = [i for i, column in enumerate(columns) if column[0] == code]
            names = [columns[i][1] for i in positions]
            if len(set(names)) != len(names):
                return None
            frame = result.iloc[:, positions].copy()
            frame.columns = names
            frames[code] = frame
        return market_data_legacy_shape(frames, period, fields, stocks)
    if len(stocks) == 1 and not any(code in result.index for code in stocks):
        if not result.columns.is_unique or (fields and not all(field in columns for field in fields)):
            return None
        return market_data_legacy_shape({stocks[0]: result}, period, fields, stocks)
    if len(fields) == 1 and columns and all(code in stocks for code in columns):
        # Single-field, multiple-stock history with time rows and stock columns.
        return {fields[0]: result.T.reindex([code for code in stocks if code in columns])}
    return None


def market_data_result_needs_fallback(result):
    """Whether a native get_market_data result is unusable for xtdata callers.

    Some QMT builds expose get_market_data but return an empty frame (or a
    scalar latest value) for the xtdata signature.  In that case the extended
    API still contains the requested history and can be converted safely.
    """
    if result is None:
        return True
    if isinstance(result, dict):
        return not result or all(getattr(value, "empty", False) for value in result.values())
    if getattr(result, "empty", False):
        return True
    # xtdata.get_market_data is expected to return a frame/dict, never a
    # scalar.  A scalar indicates the QMT context interpreted the arguments
    # using a different signature.
    return not hasattr(result, "columns") and not hasattr(result, "to_records")


def quote_plain(value):
    if type(value).__module__.startswith("pandas.") and type(value).__name__ in ("NAType", "NaTType"):
        return None
    if isinstance(value, dict):
        return {key: quote_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [quote_plain(item) for item in value]
    if hasattr(value, "tolist"):
        return quote_plain(value.tolist())
    if hasattr(value, "item"):
        return quote_plain(value.item())
    return value


def quote_records(value):
    if hasattr(value, "columns") and hasattr(value, "to_dict"):
        rows = dataframe_numeric_rows(value)
        if rows is not None:
            columns = list(value.columns)
            return quote_plain([dict(zip(columns, row)) for row in rows])
        # Keep pandas' scalar boxing for nullable, date-like and object fields.
        return quote_plain(value.to_dict("records"))
    names = getattr(getattr(value, "dtype", None), "names", None)
    if names:
        return [{name: quote_plain(row[name]) for name in names} for row in value]
    if isinstance(value, dict):
        return [quote_plain(value)] if value else []
    if isinstance(value, (list, tuple)):
        if not all(isinstance(row, dict) for row in value):
            raise ValueError("QMT quote rows must be dictionaries")
        return quote_plain(value)
    if value is None:
        return []
    raise ValueError("unsupported QMT quote data type: %s" % type(value).__name__)


def quote_callback_data(data):
    if not isinstance(data, dict):
        raise ValueError("QMT quote callback must be a stock-code dictionary")
    return {code: quote_records(value) for code, value in data.items()}


def require_l2_callable(func, method):
    if not callable(func):
        raise NotImplementedError(
            "xtdata.%s requires the native QMT callable %s; "
            "ordinary Level2 quotes/order queues cannot substitute for this data product"
            % (method, method)
        )
    return func


def thousand_price(params):
    price = params.get("price")
    return tuple(price) if params.get("price_is_range") and price is not None else price


def l2_query(func, period, params):
    if not callable(func):
        raise NotImplementedError("Level2 %s requires QMT get_market_data_ex" % period)

    def bind(field_list=None, stock_code="", start_time="", end_time="", count=-1):
        return field_list or [], stock_code, start_time, end_time, count

    if "args" in params or "kwargs" in params:
        fields, code, start, end, count = bind(*(params.get("args") or []), **(params.get("kwargs") or {}))
    else:
        fields, code, start, end, count = bind(**{key: params[key] for key in
            ("field_list", "stock_code", "start_time", "end_time", "count") if key in params})
    if not isinstance(code, str) or not code:
        raise ValueError("stock_code is required for Level2 queries")
    # Exact period, no forward filling, and no fallback to Level1 data.
    result = func(fields, [code], period, start, end, count, "none", False)
    if result is None or (isinstance(result, dict) and not result):
        return None
    if not isinstance(result, dict):
        raise ValueError("QMT get_market_data_ex must return a stock-code dictionary")
    value = result.get(code)
    if value is None:
        return None
    rows = quote_records(value)
    columns = list(getattr(value, "columns", []))
    if not columns:
        columns = list(getattr(getattr(value, "dtype", None), "names", None) or [])
    if not columns:
        columns = list(dict.fromkeys(name for row in rows for name in row))
    if fields:
        missing = [field for field in fields if columns and field not in columns]
        if missing:
            raise ValueError("QMT Level2 data is missing requested fields: %s" % ", ".join(missing))
        columns = list(fields)
        rows = [{key: row[key] for key in columns if key in row} for row in rows]
    return {"columns": columns, "records": rows}


def l2_array(result):
    if result is None:
        return None
    import numpy as np

    columns, rows = result["columns"], result["records"]
    arrays = []
    for name in columns:
        values = [row.get(name) for row in rows]
        if not values or any(value is None or isinstance(value, (dict, list, tuple)) for value in values):
            array = np.empty(len(values), dtype=object)
            array[:] = values
        else:
            array = np.asarray(values)
            if array.dtype.kind == "f" and any(isinstance(value, int) and abs(value) > 2 ** 53 for value in values):
                array = np.asarray(values, dtype=object)
        arrays.append(array)
    data = np.empty(len(rows), dtype=[(name, array.dtype) for name, array in zip(columns, arrays)])
    for name, array in zip(columns, arrays):
        data[name] = array
    return data
