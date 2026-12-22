from datetime import datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo
import requests
import pandas as pd

BASE_URL = "https://openapi.imeritz.com:9443"

# 잔고 접미사 -> 메리츠 해외거래소벤더식별번호(ovrs_exch_vndr_idno) 매핑
SUFFIX_TO_EXCHANGE_CODE = {
    "AX": "0066",  # 아멕스 (AMEX / NYSE Arca)
    "AMS": "0066",
    "AMEX": "0066",
    "A": "0066",
    "OQ": "0537",  # 나스닥 (NASDAQ)
    "NAS": "0537",
    "NASD": "0537",
    "O": "0537",
    "Q": "0537",
    "NY": "0321",  # 뉴욕 (NYSE)
    "NYS": "0321",
    "NYSE": "0321",
    "N": "0321",
    "HK": "0104",  # 홍콩
    "SS": "0215",  # 상해
    "SH": "0215",
    "SZ": "0215",
    "T": "0106",   # 도쿄
    "JP": "0106",
}

# 시세 거래소 코드(mrkt_cls_code) -> 주문 거래소 코드(ovrs_exch_vndr_idno) 매핑
QUOTE_EXCH_TO_ORDER_EXCH = {
    "OQ": "0537",  # 나스닥
    "NY": "0321",  # 뉴욕
    "AX": "0066",  # 아멕스
    "HK": "0104",  # 홍콩
    "SH": "0215",  # 상하이
    "SZ": "0215",  # 심천
    "JP": "0106",  # 도쿄
}

US_EXCHANGE_ORDER = ("OQ", "NY", "AX")

# 해외주식 주문유형 매핑: (oder_cls_code, oder_cond_cls_code, 시장가계열여부)
OVERSEAS_ORDER_TYPE_SPEC = {
    "지정가": ("01", "0", False),
    "시장가": ("05", "0", True),
    "LOO (장개시지정가)": ("31", "2", False),
    "LOC (장마감지정가)": ("32", "7", False),
    "MOO (장개시시장가)": ("33", "2", True),
    "MOC (장마감시장가)": ("34", "7", True),
}


def normalize_mac_address(mac_address: str) -> str:
    """사용자 입력 MAC 주소를 12자리 대문자 영숫자로 정규화 및 검증"""
    clean_mac = "".join(ch for ch in str(mac_address or "") if ch.isalnum()).upper()
    if len(clean_mac) != 12:
        raise ValueError("MAC 주소는 하이픈/콜론을 제외한 12자리 영숫자여야 합니다. (예: A1B2C3D4E5F6)")
    return clean_mac


def _extract_credentials(creds: dict) -> tuple[str, str, str]:
    """세션 자격증명 딕셔너리에서 (app_key, app_secret, clean_mac) 추출"""
    if not isinstance(creds, dict):
        raise ValueError("사이드바에서 메리츠증권 API 인증 정보를 먼저 입력하세요.")
    app_key = str(creds.get("app_key") or "").strip()
    app_secret = str(creds.get("app_secret") or "").strip()
    if not app_key or not app_secret:
        raise ValueError("사이드바에서 APP KEY와 APP SECRET을 먼저 입력하세요.")
    clean_mac = normalize_mac_address(creds.get("mac_address", ""))
    return app_key, app_secret, clean_mac


def get_access_token(app_key: str, app_secret: str) -> str:
    """사용자가 입력한 인증키로 메리츠 API 액세스 토큰 발급"""
    if not app_key or not app_secret:
        raise ValueError("사이드바에서 APP KEY와 APP SECRET을 먼저 입력하세요.")

    response = requests.post(
        BASE_URL + "/oauth2/token",
        headers={"content-type": "application/x-www-form-urlencoded"},
        data={
            "grant_type": "client_credentials",
            "client_id": app_key.strip(),
            "client_secret": app_secret.strip(),
            "scope": "login",
        },
        timeout=15,
    )

    try:
        result = response.json()
    except ValueError:
        result = None

    if not response.ok:
        if isinstance(result, dict):
            rsp_cd = result.get("rsp_cd", "")
            rsp_msg = result.get("rsp_msg", "")
            raise RuntimeError(f"토큰 발급 실패 [{rsp_cd}]: {rsp_msg}".strip())
        raise RuntimeError(f"토큰 발급 HTTP 오류 ({response.status_code})")

    if not isinstance(result, dict) or not result.get("access_token"):
        rsp_cd = result.get("rsp_cd", "") if isinstance(result, dict) else ""
        rsp_msg = result.get("rsp_msg", "") if isinstance(result, dict) else ""
        raise RuntimeError(f"토큰 발급 실패 [{rsp_cd}]: {rsp_msg}".strip())

    return result["access_token"]


def _parse_http_json(response: requests.Response) -> dict:
    try:
        result = response.json()
    except ValueError:
        result = None

    if not response.ok:
        if isinstance(result, dict):
            rsp_cd = result.get("rsp_cd", "")
            rsp_msg = result.get("rsp_msg", "")
            rsp_sub = result.get("rsp_sub_msg", "")
            raise RuntimeError(f"[{rsp_cd}] {rsp_msg} {rsp_sub}".strip())
        raise RuntimeError(f"HTTP {response.status_code}: {response.text}")

    return result if isinstance(result, dict) else {}


def api_get(access_token: str, mac_address: str, path: str, params=None) -> dict:
    """사용자별 MAC 주소를 헤더에 실어 GET 요청"""
    clean_mac = normalize_mac_address(mac_address)
    response = requests.get(
        BASE_URL + path,
        headers={
            "authorization": f"Bearer {access_token}",
            "mac_address": clean_mac,
        },
        params=params,
        timeout=15,
    )
    return _parse_http_json(response)


def api_post(access_token: str, mac_address: str, path: str, body=None) -> dict:
    """사용자별 MAC 주소를 헤더에 실어 POST 요청 (주문 / 정정 / 취소 실행용)"""
    clean_mac = normalize_mac_address(mac_address)
    response = requests.post(
        BASE_URL + path,
        headers={
            "authorization": f"Bearer {access_token}",
            "mac_address": clean_mac,
            "content-type": "application/json; charset=utf-8",
        },
        json=body or {},
        timeout=15,
    )
    return _parse_http_json(response)


def _parse_order_response(result: dict) -> dict:
    """메리츠 주문 계열 API 공통 응답 파싱"""
    rsp_cd = str(result.get("rsp_cd", ""))
    rsp_msg = result.get("rsp_msg", "")
    rsp_sub = result.get("rsp_sub_msg", "")
    data = result.get("data") or {}

    if rsp_cd and rsp_cd not in ("0001", "0000"):
        raise RuntimeError(f"주문 거절 [{rsp_cd}]: {rsp_msg} {rsp_sub}".strip())

    warn_code = str(data.get("warn_cls_code", "0"))
    warn_msg = data.get("warn_msg") or rsp_sub or rsp_msg
    if warn_code != "0":
        raise RuntimeError(
            f"경고주문 확인 필요 (warn_cls_code={warn_code}): {warn_msg} "
            f"-> '경고주문 확인(Y)' 체크 후 다시 실행하세요."
        )

    order_no = str(
        data.get("oder_no")
        or data.get("odno")
        or data.get("ord_no")
        or data.get("orgl_oder_no")
        or ""
    ).strip()

    order_date = str(data.get("oder_date") or "").strip()
    detail_msg = f"{rsp_msg} {rsp_sub}".strip() or "정상 접수"

    return {
        "order_no": order_no,
        "order_date": order_date,
        "message": detail_msg,
        "raw": result,
    }


def _candidate_overseas_exchanges(exchange_code: str) -> list:
    exch = (exchange_code or "OQ").strip().upper()
    if exch in US_EXCHANGE_ORDER:
        return [exch] + [c for c in US_EXCHANGE_ORDER if c != exch]
    return [exch]


def get_domestic_price(creds: dict, symbol: str, market_div_code: str = "TJ") -> dict:
    """국내주식 현재가 조회 (GET /market/v1/prices)"""
    app_key, app_secret, clean_mac = _extract_credentials(creds)
    clean_symbol = str(symbol or "").strip().upper()
    if not clean_symbol:
        raise ValueError("국내 종목코드를 입력하세요. (예: 005930 또는 A005930)")

    div_code = str(market_div_code or "TJ").strip().upper()
    if div_code not in ("J", "NJ", "TJ"):
        div_code = "TJ"

    access_token = get_access_token(app_key, app_secret)
    result = api_get(
        access_token,
        clean_mac,
        "/market/v1/prices",
        params={"mrkt_div_code": div_code, "iscd": clean_symbol},
    )

    rsp_cd = str(result.get("rsp_cd", ""))
    if rsp_cd != "0000":
        raise RuntimeError(
            f"국내 현재가 조회 실패 [{rsp_cd}]: {result.get('rsp_msg')} {result.get('rsp_sub_msg', '')}".strip()
        )

    data = result.get("data") or {}
    if not str(data.get("shrn_iscd") or "").strip():
        raise ValueError(f"'{clean_symbol}' 종목을 찾을 수 없습니다. 6자리 종목코드 또는 A005930 형식을 확인하세요.")

    return data


def get_overseas_price(creds: dict, symbol: str, exchange_code: str = "OQ") -> dict:
    """해외주식 현재가 조회 (미국 종목은 OQ/NY/AX 자동 탐색)"""
    app_key, app_secret, clean_mac = _extract_credentials(creds)
    token = get_access_token(app_key, app_secret)
    clean_sym = str(symbol).strip().upper().split(".", 1)[0]

    last_data = {}
    last_err = None

    for exch in _candidate_overseas_exchanges(exchange_code):
        delay_candidates = ("1",) if exch in ("HK", "SH") else ("0", "1")
        for delay_code in delay_candidates:
            try:
                params = {
                    "mrkt_div_code": "OV",
                    "mrkt_cls_code": exch,
                    "iscd": clean_sym,
                    "dely_rltm_cls_code": delay_code,
                }
                res = api_get(token, clean_mac, "/market/v1/overseas/prices", params=params)
                if str(res.get("rsp_cd", "")) != "0000":
                    raise RuntimeError(f"[{res.get('rsp_cd')}] {res.get('rsp_msg')}".strip())

                data = res.get("data") or {}
                if str(data.get("iscd", "")).strip() or float(str(data.get("prpr", 0) or 0)) > 0:
                    data["_queried_exchange"] = exch
                    data["_order_exchange_code"] = QUOTE_EXCH_TO_ORDER_EXCH.get(exch, "0537")
                    data["_delay_code"] = delay_code
                    return data
                last_data = data
            except Exception as exc:
                last_err = exc

    if last_data:
        return last_data
    if last_err:
        raise last_err
    return {}


def _parse_candle_rows(rows: list, close_key: str) -> pd.DataFrame:
    """일봉 응답 배열을 차트용 DataFrame(date, open, high, low, close, volume)으로 변환"""
    if not isinstance(rows, list) or not rows:
        return pd.DataFrame()

    parsed = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        raw_date = str(r.get("date", "")).strip()
        fmt_date = (
            f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"
            if (len(raw_date) == 8 and raw_date.isdigit())
            else raw_date
        )

        try:
            o = float(str(r.get("oprc", 0)).replace(",", ""))
            h = float(str(r.get("hprc", 0)).replace(",", ""))
            l = float(str(r.get("lprc", 0)).replace(",", ""))
            c = float(str(r.get(close_key, 0)).replace(",", ""))
            v = float(str(r.get("acml_vol", 0)).replace(",", ""))
        except (TypeError, ValueError):
            continue

        if fmt_date and c > 0:
            parsed.append({"date": fmt_date, "open": o, "high": h, "low": l, "close": c, "volume": v})

    if not parsed:
        return pd.DataFrame()
    return pd.DataFrame(parsed).sort_values("date").reset_index(drop=True)


def _parse_orderbook_data(data: dict, is_domestic: bool) -> dict:
    """국내/해외 10단계 호가 응답을 호가창 포맷으로 변환"""
    if not isinstance(data, dict):
        return {}

    asks, bids = [], []
    for i in range(1, 11):
        ask_key = "askp" if (is_domestic and i == 1) else f"askp{i}"
        bid_key = "bidp" if (is_domestic and i == 1) else f"bidp{i}"

        try:
            ask_prc = float(str(data.get(ask_key, 0)).replace(",", "") or 0)
            ask_vol = int(float(str(data.get(f"askp_rsqn{i}", 0)).replace(",", "") or 0))
        except (TypeError, ValueError):
            ask_prc, ask_vol = 0.0, 0

        try:
            bid_prc = float(str(data.get(bid_key, 0)).replace(",", "") or 0)
            bid_vol = int(float(str(data.get(f"bidp_rsqn{i}", 0)).replace(",", "") or 0))
        except (TypeError, ValueError):
            bid_prc, bid_vol = 0.0, 0

        if ask_prc > 0:
            asks.append({"price": ask_prc, "volume": ask_vol})
        if bid_prc > 0:
            bids.append({"price": bid_prc, "volume": bid_vol})

    try:
        total_ask = int(float(str(data.get("total_askp_rsqn", 0)).replace(",", "") or 0))
        total_bid = int(float(str(data.get("total_bidp_rsqn", 0)).replace(",", "") or 0))
    except (TypeError, ValueError):
        total_ask = sum(x["volume"] for x in asks)
        total_bid = sum(x["volume"] for x in bids)

    return {"asks": asks, "bids": bids, "total_ask": total_ask, "total_bid": total_bid}


def get_domestic_daily_chart(
    creds: dict,
    symbol: str,
    market_div_code: str = "TJ",
    from_date: str = "",
    to_date: str = "",
) -> pd.DataFrame:
    """국내주식 일봉 조회 (/market/v1/candles/days, ohhts_1002_003r)"""
    app_key, app_secret, clean_mac = _extract_credentials(creds)
    token = get_access_token(app_key, app_secret)
    clean_sym = str(symbol).strip().upper()
    if clean_sym.startswith("A") and len(clean_sym) == 7:
        clean_sym = clean_sym[1:]

    params = {
        "mrkt_div_code": market_div_code or "TJ",
        "iscd": clean_sym,
        "exch_use_yn": "Y",
        "mod_stpr_cls_code": "0",
    }
    if from_date and to_date:
        params["from"] = from_date
        params["to"] = to_date

    res = api_get(token, clean_mac, "/market/v1/candles/days", params=params)
    if str(res.get("rsp_cd", "")) != "0000":
        raise RuntimeError(f"[{res.get('rsp_cd')}] {res.get('rsp_msg')} {res.get('rsp_sub_msg', '')}".strip())

    return _parse_candle_rows(res.get("data") or [], close_key="stck_clpr")


def get_domestic_orderbook(creds: dict, symbol: str, market_div_code: str = "TJ") -> dict:
    """국내주식 10단계 호가 조회 (/market/v1/orderbook, ohhts_1001_005r)"""
    app_key, app_secret, clean_mac = _extract_credentials(creds)
    token = get_access_token(app_key, app_secret)
    clean_sym = str(symbol).strip().upper()
    if clean_sym.startswith("A") and len(clean_sym) == 7:
        clean_sym = clean_sym[1:]

    res = api_get(
        token,
        clean_mac,
        "/market/v1/orderbook",
        params={"mrkt_div_code": market_div_code or "TJ", "iscd": clean_sym},
    )
    if str(res.get("rsp_cd", "")) != "0000":
        raise RuntimeError(f"[{res.get('rsp_cd')}] {res.get('rsp_msg')} {res.get('rsp_sub_msg', '')}".strip())

    return _parse_orderbook_data(res.get("data") or {}, is_domestic=True)


def get_overseas_daily_chart(
    creds: dict,
    symbol: str,
    exchange_code: str = "OQ",
    from_date: str = "",
    to_date: str = "",
) -> pd.DataFrame:
    """해외주식 일봉 조회 (/market/v1/overseas/candles/days, 미국 거래소 자동 탐색)"""
    app_key, app_secret, clean_mac = _extract_credentials(creds)
    token = get_access_token(app_key, app_secret)
    clean_sym = str(symbol).strip().upper().split(".", 1)[0]

    last_err = None
    for exch in _candidate_overseas_exchanges(exchange_code):
        base_params = {
            "mrkt_div_code": "OV",
            "mrkt_cls_code": exch,
            "iscd": clean_sym,
            "mod_stpr_cls_code": "0",
        }
        if from_date and to_date:
            base_params["from"] = from_date
            base_params["to"] = to_date

        for delay_code in ("0", "1"):
            try:
                res = api_get(
                    token,
                    clean_mac,
                    "/market/v1/overseas/candles/days",
                    params={**base_params, "dely_rltm_cls_code": delay_code},
                )
                if str(res.get("rsp_cd", "")) != "0000":
                    raise RuntimeError(
                        f"[{res.get('rsp_cd')}] {res.get('rsp_msg')} {res.get('rsp_sub_msg', '')}".strip()
                    )
                df = _parse_candle_rows(res.get("data") or [], close_key="prpr")
                if not df.empty:
                    return df
            except Exception as exc:
                last_err = exc

    if last_err:
        raise last_err
    return pd.DataFrame()


def get_overseas_orderbook(creds: dict, symbol: str, exchange_code: str = "OQ") -> dict:
    """해외주식 10단계 호가 조회 (/market/v1/overseas/orderbook, 미국 거래소 자동 탐색)"""
    app_key, app_secret, clean_mac = _extract_credentials(creds)
    token = get_access_token(app_key, app_secret)
    clean_sym = str(symbol).strip().upper().split(".", 1)[0]

    last_err = None
    for exch in _candidate_overseas_exchanges(exchange_code):
        try:
            params = {
                "mrkt_div_code": "OV",
                "mrkt_cls_code": exch,
                "iscd": clean_sym,
                "dely_rltm_cls_code": "0",
            }
            res = api_get(token, clean_mac, "/market/v1/overseas/orderbook", params=params)
            if str(res.get("rsp_cd", "")) != "0000":
                raise RuntimeError(
                    f"[{res.get('rsp_cd')}] {res.get('rsp_msg')} {res.get('rsp_sub_msg', '')}".strip()
                )
            ob = _parse_orderbook_data(res.get("data") or {}, is_domestic=False)
            if ob.get("asks") or ob.get("bids"):
                return ob
        except Exception as exc:
            last_err = exc

    if last_err:
        raise last_err
    return {}


def get_account_snapshot(creds: dict) -> dict:
    """계좌 예수금, 자산평가, 보유 종목 조회"""
    def to_decimal(value):
        try:
            return Decimal(str(value or "0"))
        except (InvalidOperation, ValueError):
            return Decimal("0")

    app_key, app_secret, clean_mac = _extract_credentials(creds)
    access_token = get_access_token(app_key, app_secret)

    deposit_result = api_get(access_token, clean_mac, "/accounts/v1/me/deposit")
    valuation_result = api_get(access_token, clean_mac, "/accounts/v1/me/valuation")
    holdings_result = api_get(
        access_token, clean_mac, "/accounts/v1/me/holdings", params={"nthn_rmnd_incu_yn": "N"}
    )
    overseas_holdings_result = api_get(access_token, clean_mac, "/accounts/v1/me/overseas/holdings")
    currency_result = api_get(access_token, clean_mac, "/accounts/v1/me/overseas/currencies")

    deposit = deposit_result.get("data") or {}
    valuation = valuation_result.get("data") or {}
    holdings = holdings_result.get("data") or []
    overseas_currencies = currency_result.get("data") or []
    overseas_holdings = overseas_holdings_result.get("data") or []

    stock_holdings = []
    for h in holdings:
        if h.get("pros_trgt_cls_code") != "J":
            continue
        item = dict(h)
        quantity = to_decimal(h.get("rmnd_qty"))
        buy_price = to_decimal(h.get("byng_unpr"))
        current_price = to_decimal(h.get("psnt_prc"))
        item["profit_usd"] = float((current_price - buy_price) * quantity)
        item["profit_krw"] = float(to_decimal(h.get("vltn_prls_amt")))
        stock_holdings.append(item)

    krw_buy_amount_by_symbol = {}
    foreign_buy_amount_by_symbol = {}
    for h in stock_holdings:
        symbol = h.get("iscd")
        if symbol:
            krw_buy_amount_by_symbol[symbol] = (
                krw_buy_amount_by_symbol.get(symbol, Decimal("0")) + to_decimal(h.get("byng_amt"))
            )

    for h in overseas_holdings:
        symbol = h.get("iscd")
        if symbol:
            foreign_buy_amount_by_symbol[symbol] = (
                foreign_buy_amount_by_symbol.get(symbol, Decimal("0")) + to_decimal(h.get("byov_camt"))
            )

    for h in overseas_holdings:
        symbol = h.get("iscd")
        krw_buy_amount = krw_buy_amount_by_symbol.get(symbol, Decimal("0"))
        foreign_buy_amount = foreign_buy_amount_by_symbol.get(symbol, Decimal("0"))
        h["byng_amt_krw"] = float(krw_buy_amount) if krw_buy_amount > 0 else None
        h["buy_fx_estimated"] = (
            float(krw_buy_amount / foreign_buy_amount)
            if (krw_buy_amount > 0 and foreign_buy_amount > 0)
            else None
        )

    return {
        "deposit": deposit,
        "valuation": valuation,
        "holdings": stock_holdings,
        "overseas_currencies": overseas_currencies,
        "overseas_holdings": overseas_holdings,
    }


def _normalize_overseas_symbol(symbol: str, exchange_code: str = "") -> tuple[str, str]:
    clean = str(symbol).strip().upper()
    if "." in clean:
        ticker, suffix = clean.split(".", 1)
        mapped = SUFFIX_TO_EXCHANGE_CODE.get(suffix.strip(), "0066")
        return ticker.strip(), (exchange_code.strip() or mapped)
    return clean, (exchange_code.strip() or "0537")


def _format_overseas_price(price: float) -> str:
    """해외주식 주문가격: 소수점 이하 4자리까지 문자열 변환 (IGW50002 방지)"""
    rounded = round(float(price), 4)
    if rounded <= 0:
        return "0"
    return f"{rounded:.4f}".rstrip("0").rstrip(".") or "0"


def _normalize_order_date(order_date: str) -> str:
    digits = "".join(ch for ch in str(order_date or "") if ch.isdigit())
    if len(digits) == 8:
        return digits
    if not digits:
        return datetime.now(ZoneInfo("America/New_York")).strftime("%Y%m%d")
    raise ValueError("주문일자는 YYYYMMDD 형식의 8자리 숫자여야 합니다. (예: 20261211)")


def _parse_orig_order_no(orig_order_no) -> int:
    clean = str(orig_order_no or "").strip()
    if not clean or not clean.isdigit():
        raise ValueError("원주문번호는 숫자만 입력해야 합니다.")
    return int(clean)


def place_order(
    creds: dict,
    market: str,
    side: str,
    symbol: str,
    order_type: str,
    quantity: float,
    price: float,
    exchange_code: str = "",
    warn_confirm: bool = False,
) -> dict:
    """신규 매수 / 매도 주문 실행 (지정가, 시장가, LOO, LOC, MOO, MOC 지원)"""
    app_key, app_secret, clean_mac = _extract_credentials(creds)
    raw_symbol = str(symbol).strip().upper()
    if not raw_symbol:
        raise ValueError("종목코드가 비어 있습니다.")
    if quantity <= 0:
        raise ValueError("주문 수량은 0보다 커야 합니다.")

    is_overseas = market.startswith("해외")
    is_buy = (side == "매수")
    access_token = get_access_token(app_key, app_secret)

    if is_overseas:
        cls_code, cond_code, is_market_like = OVERSEAS_ORDER_TYPE_SPEC.get(
            order_type, ("01", "0", False)
        )
        if not is_market_like and price <= 0:
            raise ValueError(f"{order_type} 주문은 주문 단가가 0보다 크게 입력되어야 합니다.")

        ticker, vndr_idno = _normalize_overseas_symbol(raw_symbol, exchange_code)
        path = "/trading/v1/overseas/orders/buy" if is_buy else "/trading/v1/overseas/orders/sell"
        qty_num = int(quantity) if float(quantity).is_integer() else round(float(quantity), 6)
        payload = {
            "ovrs_stck_symb_iscd": ticker,
            "ovrs_exch_vndr_idno": vndr_idno,
            "oder_cls_code": cls_code,
            "odqt": qty_num,
            "ovrs_stck_oder_prc": "0" if is_market_like else _format_overseas_price(price),
            "oder_cond_cls_code": cond_code,
        }
        if warn_confirm:
            payload["warn_cnfr_yn"] = "Y"
    else:
        is_market_like = (order_type == "시장가")
        if not is_market_like and price <= 0:
            raise ValueError("지정가 주문은 주문 단가가 0보다 커야 합니다.")
        path = "/trading/v1/orders/buy" if is_buy else "/trading/v1/orders/sell"
        payload = {
            "iscd": raw_symbol,
            "ord_dvsn": "01" if is_market_like else "00",
            "ord_qty": str(int(quantity)),
            "ord_unpr": "0" if is_market_like else str(int(price)),
        }

    try:
        result = api_post(access_token, clean_mac, path, body=payload)
        return _parse_order_response(result)
    except Exception as exc:
        raise RuntimeError(f"{exc} | 전송데이터={payload}")


def modify_order(
    creds: dict,
    market: str,
    orig_order_no: str,
    symbol: str,
    order_type: str,
    quantity: float,
    price: float,
    order_date: str = "",
    exchange_code: str = "",
    warn_confirm: bool = False,
) -> dict:
    """기존 미체결 주문 정정 (수량 / 단가 변경, LOO·LOC·MOO·MOC 포함)"""
    app_key, app_secret, clean_mac = _extract_credentials(creds)
    orig_no_int = _parse_orig_order_no(orig_order_no)
    clean_date = _normalize_order_date(order_date)

    if quantity <= 0:
        raise ValueError("정정 수량은 0보다 커야 합니다.")

    is_overseas = market.startswith("해외")
    access_token = get_access_token(app_key, app_secret)

    if is_overseas:
        cls_code, cond_code, is_market_like = OVERSEAS_ORDER_TYPE_SPEC.get(
            order_type, ("01", "0", False)
        )
        if not is_market_like and price <= 0:
            raise ValueError(f"{order_type} 정정은 단가가 0보다 커야 합니다.")

        path = "/trading/v1/overseas/orders/modify"
        qty_num = int(quantity) if float(quantity).is_integer() else round(float(quantity), 6)
        payload = {
            "oder_date": clean_date,
            "orgl_oder_no": orig_no_int,
            "oder_cls_code": cls_code,
            "odqt": qty_num,
            "ovrs_stck_oder_prc": "0" if is_market_like else _format_overseas_price(price),
            "oder_cond_cls_code": cond_code,
        }
        if warn_confirm:
            payload["warn_cnfr_yn"] = "Y"
    else:
        is_market_like = (order_type == "시장가")
        if not is_market_like and price <= 0:
            raise ValueError("지정가 정정은 단가가 0보다 커야 합니다.")
        raw_symbol = str(symbol).strip().upper()
        path = "/trading/v1/orders/modify"
        payload = {
            "orgn_odno": str(orig_no_int),
            "iscd": raw_symbol,
            "ord_dvsn": "01" if is_market_like else "00",
            "ord_qty": str(int(quantity)),
            "ord_unpr": "0" if is_market_like else str(int(price)),
        }

    try:
        result = api_post(access_token, clean_mac, path, body=payload)
        return _parse_order_response(result)
    except Exception as exc:
        raise RuntimeError(f"{exc} | 전송데이터={payload}")


def cancel_order(
    creds: dict,
    market: str,
    orig_order_no: str,
    symbol: str,
    quantity: float,
    order_date: str = "",
    order_type: str = "지정가",
    exchange_code: str = "",
    warn_confirm: bool = False,
) -> dict:
    """기존 미체결 주문 취소 (LOO·LOC·MOO·MOC 포함)"""
    app_key, app_secret, clean_mac = _extract_credentials(creds)
    orig_no_int = _parse_orig_order_no(orig_order_no)
    clean_date = _normalize_order_date(order_date)

    if quantity <= 0:
        raise ValueError("취소 수량은 0보다 커야 합니다.")

    is_overseas = market.startswith("해외")
    access_token = get_access_token(app_key, app_secret)

    if is_overseas:
        cls_code, cond_code, _ = OVERSEAS_ORDER_TYPE_SPEC.get(
            order_type, ("01", "0", False)
        )
        path = "/trading/v1/overseas/orders/cancel"
        qty_num = int(quantity) if float(quantity).is_integer() else round(float(quantity), 6)
        payload = {
            "oder_date": clean_date,
            "orgl_oder_no": orig_no_int,
            "oder_cls_code": cls_code,
            "odqt": qty_num,
            "oder_cond_cls_code": cond_code,
        }
        if warn_confirm:
            payload["warn_cnfr_yn"] = "Y"
    else:
        raw_symbol = str(symbol).strip().upper()
        path = "/trading/v1/orders/cancel"
        payload = {
            "orgn_odno": str(orig_no_int),
            "iscd": raw_symbol,
            "ord_qty": str(int(quantity)),
        }

    try:
        result = api_post(access_token, clean_mac, path, body=payload)
        return _parse_order_response(result)
    except Exception as exc:
        raise RuntimeError(f"{exc} | 전송데이터={payload}")
