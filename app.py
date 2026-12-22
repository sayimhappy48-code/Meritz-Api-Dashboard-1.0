import json
import math
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

import meritz_api

# ------------------------------------------------------------
# 거래소 및 시장 코드 상수
# ------------------------------------------------------------
OVERSEAS_EXCHANGES = {
    "0066": "아멕스 (0066)",
    "0537": "나스닥 (0537)",
    "0321": "뉴욕 (0321)",
    "0104": "홍콩 (0104)",
    "0215": "상해 (0215)",
    "0106": "도쿄 (0106)",
}

QUOTE_OVERSEAS_EXCHANGES = {
    "OQ": "나스닥 (OQ)",
    "NY": "뉴욕 (NY)",
    "AX": "아멕스 (AX)",
    "HK": "홍콩 (HK)",
    "SH": "상하이 (SH)",
    "SZ": "심천 (SZ)",
    "JP": "도쿄 (JP)",
}

QUOTE_DOMESTIC_MARKETS = {
    "TJ": "KRX + NXT 통합 (TJ)",
    "J": "KRX 정규장 (J)",
    "NJ": "NXT 대체거래소 (NJ)",
}

SUFFIX_TO_EXCH = {
    "AX": "0066",
    "AMS": "0066",
    "AMEX": "0066",
    "A": "0066",
    "OQ": "0537",
    "NAS": "0537",
    "NASD": "0537",
    "O": "0537",
    "Q": "0537",
    "NY": "0321",
    "NYS": "0321",
    "NYSE": "0321",
    "N": "0321",
    "HK": "0104",
    "SS": "0215",
    "SH": "0215",
    "SZ": "0215",
    "T": "0106",
    "JP": "0106",
}

SUFFIX_TO_QUOTE_EXCH = {
    "AX": "AX",
    "AMS": "AX",
    "AMEX": "AX",
    "A": "AX",
    "OQ": "OQ",
    "NAS": "OQ",
    "NASD": "OQ",
    "O": "OQ",
    "Q": "OQ",
    "NY": "NY",
    "NYS": "NY",
    "NYSE": "NY",
    "N": "NY",
    "HK": "HK",
    "SS": "SH",
    "SH": "SH",
    "SZ": "SZ",
    "T": "JP",
    "JP": "JP",
}

PRDY_SIGN_LABELS = {
    "1": "상한 ▲",
    "2": "상승 ▲",
    "3": "보합 -",
    "4": "하한 ▼",
    "5": "하락 ▼",
}

ORDER_TO_QUOTE_EXCH = {
    "0066": "AX",
    "0537": "OQ",
    "0321": "NY",
    "0104": "HK",
    "0215": "SH",
    "0106": "JP",
}


def resolve_overseas_exchanges(raw_code: str, overseas_item: dict = None) -> tuple[str, str]:
    """보유 종목 정보에서 (주문용 거래소코드, 시세용 거래소코드)를 추출합니다."""
    clean = str(raw_code or "").strip().upper()
    suffix = clean.split(".", 1)[1].strip() if "." in clean else ""

    if suffix in SUFFIX_TO_EXCH:
        return SUFFIX_TO_EXCH[suffix], SUFFIX_TO_QUOTE_EXCH.get(suffix, "OQ")

    if isinstance(overseas_item, dict):
        ord_ex = str(overseas_item.get("ovrs_exch_vndr_idno", "")).strip()
        if ord_ex in ORDER_TO_QUOTE_EXCH:
            return ord_ex, ORDER_TO_QUOTE_EXCH[ord_ex]

        q_ex = str(overseas_item.get("mrkt_cls_code", "")).strip().upper()
        if q_ex in SUFFIX_TO_QUOTE_EXCH:
            return SUFFIX_TO_EXCH[q_ex], SUFFIX_TO_QUOTE_EXCH[q_ex]

    return "0537", "OQ"


st.set_page_config(page_title="메리츠증권 계좌 API 대시보드", page_icon="📊", layout="wide")

st.markdown("""
<style>
[data-stale="true"] {
    opacity: 1 !important;
    transition: none !important;
}

.block-container { padding-top: 0.8rem; padding-bottom: 0.8rem; }
[data-testid="stMetric"] { padding: 0.15rem 0.1rem; }
[data-testid="stMetricLabel"] { font-size: 0.78rem !important; }
[data-testid="stMetricValue"] { font-size: 1.35rem !important; }
[data-testid="stMetricDelta"] { font-size: 0.72rem !important; }
[data-testid="stCaptionContainer"] { font-size: 0.72rem; }
h1, h2, h3, h4 { margin-top: 0.25rem !important; margin-bottom: 0.35rem !important; }
hr { margin: 0.45rem 0 !important; }

section.main button[data-testid="stBaseButton-secondary"],
section[data-testid="stMain"] button[data-testid="stBaseButton-secondary"],
section.main button[kind="secondary"],
section[data-testid="stMain"] button[kind="secondary"] {
    border-radius: 10px !important;
    border: 1px solid rgba(128, 128, 128, 0.35) !important;
    background: rgba(128, 128, 128, 0.12) !important;
    padding: 0.35rem 0.8rem !important;
}
section.main button[data-testid="stBaseButton-secondary"]:hover,
section[data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover,
section.main button[kind="secondary"]:hover,
section[data-testid="stMain"] button[kind="secondary"]:hover {
    border-color: #3b82f6 !important;
    color: #3b82f6 !important;
}
section.main button[data-testid="stBaseButton-primary"],
section[data-testid="stMain"] button[data-testid="stBaseButton-primary"],
section.main button[kind="primary"],
section[data-testid="stMain"] button[kind="primary"] {
    border-radius: 10px !important;
    background: #2563eb !important;
    background-color: #2563eb !important;
    border: 1px solid #2563eb !important;
    color: #ffffff !important;
    font-weight: 600 !important;
    padding: 0.35rem 0.8rem !important;
}
section.main button[data-testid="stBaseButton-primary"]:hover,
section[data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover,
section.main button[kind="primary"]:hover,
section[data-testid="stMain"] button[kind="primary"]:hover {
    background: #1d4ed8 !important;
    background-color: #1d4ed8 !important;
    border-color: #1d4ed8 !important;
}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------
# 사용자 인증 정보 및 세션 가상 MAC 자동 생성 헬퍼
# ------------------------------------------------------------
def get_session_mac_address() -> str:
    """세션당 1회 IEEE 802 로컬 관리 규격(02 시작 12자리 16진수) 가상 MAC을 생성해 유지합니다."""
    mac = st.session_state.get("_session_virtual_mac")
    if not mac or len(mac) != 12:
        mac = f"02{secrets.token_hex(5).upper()}"
        st.session_state["_session_virtual_mac"] = mac
    return mac


def get_user_credentials() -> dict:
    """현재 브라우저 세션의 API 인증 정보와 자동 생성된 세션 MAC 주소를 반환합니다."""
    return {
        "app_key": str(st.session_state.get("user_app_key") or "").strip(),
        "app_secret": str(st.session_state.get("user_app_secret") or "").strip(),
        "mac_address": get_session_mac_address(),
    }


def has_valid_credentials() -> bool:
    creds = get_user_credentials()
    return bool(creds["app_key"] and creds["app_secret"])


# ------------------------------------------------------------
# 브라우저 세션 저장 및 불러오기 (스냅샷 / 주문 이력 / JSON 백업)
# ------------------------------------------------------------
def save_meritz_snapshot(snapshot):
    """직전 기록과 데이터가 다를 때만 새 스냅샷을 현재 브라우저 세션에 저장합니다."""
    snapshots = st.session_state.setdefault("session_snapshots", [])

    if snapshots:
        latest_entry = snapshots[-1]
        if latest_entry.get("snapshot") == snapshot:
            return latest_entry.get("fetched_at"), False

    fetched_at = datetime.now().astimezone().isoformat(timespec="seconds")
    snapshots.append({
        "fetched_at": fetched_at,
        "snapshot": snapshot,
    })
    return fetched_at, True


def load_meritz_history():
    """브라우저 세션에 저장된 계좌 조회 기록을 시간순 DataFrame으로 반환합니다."""
    snapshots = st.session_state.get("session_snapshots") or []
    history_rows = []

    for entry in snapshots:
        if not isinstance(entry, dict):
            continue
        fetched_at = entry.get("fetched_at")
        snapshot = entry.get("snapshot")
        if not isinstance(snapshot, dict):
            continue

        valuation = snapshot.get("valuation") or {}
        deposit = snapshot.get("deposit") or {}
        currencies = snapshot.get("overseas_currencies") or []

        usd_currency = next(
            (
                item for item in currencies
                if isinstance(item, dict) and str(item.get("crcd", "")).upper() == "USD"
            ),
            None,
        )

        def to_number(value):
            try:
                return float(str(value).replace(",", "").strip())
            except (TypeError, ValueError):
                return 0.0

        history_rows.append({
            "조회 시각": fetched_at,
            "계좌 총자산": to_number(valuation.get("aset_vltn_amt")),
            "주식 평가금액": to_number(valuation.get("mksc_vltn_amt")),
            "원화 예수금": to_number(get_krw_cash_value(valuation, deposit)),
            "달러 예수금(원화)": to_number(
                usd_currency.get("excl_wncr_vltn_amt")
            ) if usd_currency else 0.0,
        })

    history_df = pd.DataFrame(history_rows)

    if not history_df.empty:
        history_df["조회 시각"] = pd.to_datetime(
            history_df["조회 시각"], errors="coerce"
        )
        history_df = history_df.dropna(subset=["조회 시각"])
        history_df = history_df.sort_values("조회 시각")

    return history_df


def save_order_log(
    market,
    side,
    symbol,
    order_type,
    quantity,
    price,
    status,
    message="",
    order_no="",
    order_date="",
):
    """주문 요청 결과를 현재 브라우저 세션에 기록합니다."""
    orders = st.session_state.setdefault("session_orders", [])
    ordered_at = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
    orders.insert(0, {
        "주문시각": ordered_at,
        "주문번호": str(order_no or ""),
        "주문일자": str(order_date or ""),
        "시장": market,
        "구분": side,
        "종목코드": symbol,
        "주문유형": order_type,
        "수량": float(quantity),
        "주문단가": float(price),
        "상태": status,
        "메시지": message,
    })


def load_recent_orders(limit=20):
    """브라우저 세션의 최근 주문 내역을 반환합니다."""
    orders = st.session_state.get("session_orders") or []
    if not orders:
        return pd.DataFrame()
    return pd.DataFrame(orders[:limit])


def build_backup_json() -> str:
    """현재 세션의 스냅샷 및 주문 이력을 JSON 문자열로 직렬화합니다."""
    payload = {
        "version": 1,
        "exported_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "snapshots": st.session_state.get("session_snapshots") or [],
        "orders": st.session_state.get("session_orders") or [],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


def restore_backup_json(raw_bytes: bytes) -> tuple[int, int]:
    """업로드된 JSON 백업 파일에서 스냅샷과 주문 이력을 복원합니다."""
    data = json.loads(raw_bytes.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("올바른 JSON 백업 형식이 아닙니다.")

    snapshots = data.get("snapshots") or []
    orders = data.get("orders") or []
    if not isinstance(snapshots, list) or not isinstance(orders, list):
        raise ValueError("백업 파일 내 snapshots 또는 orders 형식이 올바르지 않습니다.")

    valid_snapshots = [
        item for item in snapshots
        if isinstance(item, dict) and isinstance(item.get("snapshot"), dict) and item.get("fetched_at")
    ]
    valid_orders = [item for item in orders if isinstance(item, dict)]

    st.session_state["session_snapshots"] = valid_snapshots
    st.session_state["session_orders"] = valid_orders

    if valid_snapshots:
        latest = valid_snapshots[-1]
        st.session_state["meritz_snapshot"] = latest["snapshot"]
        st.session_state["meritz_fetched_at"] = latest["fetched_at"]
        st.session_state["meritz_last_saved_at"] = latest["fetched_at"]

    return len(valid_snapshots), len(valid_orders)


# ------------------------------------------------------------
# 메리츠 API 데이터 표시용 보조 함수
# ------------------------------------------------------------
def safe_number(value, default=0.0):
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return default


def get_krw_cash_value(valuation, deposit):
    """원화 예수금은 계좌 평가 API의 D+2 예수금을 우선 사용합니다."""
    value = valuation.get("d2_aft_tfam")
    if value is None or value == "":
        value = deposit.get("tfam")
    return value


def get_usd_fx_rate(snapshot):
    """스냅샷에서 USD 평가환율을 추출합니다."""
    if not isinstance(snapshot, dict):
        return 0.0
    currencies = snapshot.get("overseas_currencies")
    if not isinstance(currencies, list):
        return 0.0
    usd_currency = next(
        (
            item for item in currencies
            if isinstance(item, dict) and str(item.get("crcd", "")).upper() == "USD"
        ),
        None
    )
    return safe_number(usd_currency.get("vltn_exrt")) if usd_currency else 0.0


# ------------------------------------------------------------
# 앱 세션 상태 초기화
# ------------------------------------------------------------
get_session_mac_address()

for state_key, default_value in [
    ("meritz_snapshot", None),
    ("meritz_fetched_at", None),
    ("meritz_last_save_attempt_at", None),
    ("meritz_last_saved_at", None),
    ("meritz_fetch_in_progress", False),
    ("meritz_dashboard_view", "자산 비중"),
    ("session_snapshots", []),
    ("session_orders", []),
    ("search_last_result", None),
    ("search_last_market", None),
    ("prefill_trade", None),
    ("search_last_candles", None),
    ("search_last_orderbook", None),
    ("prefill_search", None),
]:
    if state_key not in st.session_state:
        st.session_state[state_key] = default_value


# ------------------------------------------------------------
# 메리츠 API 조회 / 저장 / 주문 처리
# ------------------------------------------------------------
def fetch_meritz_account(show_success=True):
    """메리츠 API를 조회해 현재 세션의 메모리 데이터를 갱신합니다."""
    if st.session_state.get("meritz_fetch_in_progress", False):
        return False

    st.session_state["meritz_fetch_in_progress"] = True

    try:
        creds = get_user_credentials()
        new_snapshot = meritz_api.get_account_snapshot(creds)

        if not isinstance(new_snapshot, dict):
            st.error("메리츠 API 응답 형식이 올바르지 않습니다. 기존 데이터를 유지합니다.")
            return False

        fetched_at = datetime.now().astimezone().isoformat(timespec="seconds")
        st.session_state["meritz_snapshot"] = new_snapshot
        st.session_state["meritz_fetched_at"] = fetched_at

        if show_success:
            st.success("메리츠 계좌 조회가 완료됐습니다.")

        return True

    except Exception as exc:
        st.error(f"메리츠 계좌 조회에 실패했습니다: {exc}")
        return False

    finally:
        st.session_state["meritz_fetch_in_progress"] = False


def store_current_meritz_snapshot(show_success=True):
    """현재 메모리에 있는 조회 데이터를 브라우저 세션 기록에 저장합니다."""
    snapshot = st.session_state.get("meritz_snapshot")
    if not isinstance(snapshot, dict):
        st.warning("저장할 API 데이터가 없습니다. 먼저 계좌 정보를 조회하세요.")
        return False

    try:
        saved_at, inserted = save_meritz_snapshot(snapshot)

        attempt_at = datetime.now().astimezone().isoformat(timespec="seconds")
        st.session_state["meritz_last_save_attempt_at"] = attempt_at
        st.session_state["meritz_last_saved_at"] = saved_at

        if show_success:
            if inserted:
                st.success("현재 조회 데이터의 새 스냅샷을 세션 기록에 저장했습니다.")
            else:
                st.info("직전 저장 데이터와 동일하여 새 기록은 추가하지 않았습니다.")

        return True

    except Exception as exc:
        st.error(f"세션 저장에 실패했습니다: {exc}")
        return False


def execute_meritz_order(market, side, symbol, order_type, quantity, price, exchange_code="", warn_confirm=False):
    """meritz_api.py의 신규 주문 함수를 호출합니다."""
    try:
        creds = get_user_credentials()
        res = meritz_api.place_order(
            creds=creds,
            market=market,
            side=side,
            symbol=symbol,
            order_type=order_type,
            quantity=quantity,
            price=price,
            exchange_code=exchange_code,
            warn_confirm=warn_confirm,
        )

        if isinstance(res, dict):
            order_no = res.get("order_no", "")
            order_date = res.get("order_date", "")
            msg = res.get("message", "주문 접수 완료")
        else:
            order_no = ""
            order_date = ""
            msg = str(res) if res is not None else "주문 접수 완료"

        if not order_date:
            tz = ZoneInfo("America/New_York") if market.startswith("해외") else ZoneInfo("Asia/Seoul")
            order_date = datetime.now(tz).strftime("%Y%m%d")

        save_order_log(
            market=market,
            side=side,
            symbol=symbol,
            order_type=order_type,
            quantity=quantity,
            price=price,
            status="접수완료",
            message=msg,
            order_no=order_no,
            order_date=order_date,
        )
        display = f"주문번호 [{order_no}] (일자 {order_date}) {msg}".strip() if order_no else msg
        return True, display

    except Exception as exc:
        err_msg = f"주문 실행 오류: {exc}"
        save_order_log(market, side, symbol, order_type, quantity, price, "실패", err_msg)
        return False, err_msg


def execute_meritz_modify_or_cancel(
    action,
    market,
    orig_order_no,
    symbol,
    order_type,
    quantity,
    price,
    order_date="",
    exchange_code="",
    warn_confirm=False,
):
    """meritz_api.py의 주문 정정 또는 취소 함수를 호출합니다."""
    try:
        creds = get_user_credentials()
        if action == "정정":
            res = meritz_api.modify_order(
                creds=creds,
                market=market,
                orig_order_no=orig_order_no,
                symbol=symbol,
                order_type=order_type,
                quantity=quantity,
                price=price,
                order_date=order_date,
                exchange_code=exchange_code,
                warn_confirm=warn_confirm,
            )
        else:
            res = meritz_api.cancel_order(
                creds=creds,
                market=market,
                orig_order_no=orig_order_no,
                symbol=symbol,
                quantity=quantity,
                order_date=order_date,
                order_type=order_type,
                exchange_code=exchange_code,
                warn_confirm=warn_confirm,
            )

        if isinstance(res, dict):
            new_order_no = res.get("order_no") or orig_order_no
            new_order_date = res.get("order_date") or order_date
            msg = res.get("message", f"{action} 접수 완료")
        else:
            new_order_no = orig_order_no
            new_order_date = order_date
            msg = str(res) if res is not None else f"{action} 접수 완료"

        save_order_log(
            market=market,
            side=action,
            symbol=symbol or "-",
            order_type=order_type,
            quantity=quantity,
            price=0.0 if action == "취소" else price,
            status=f"{action}완료",
            message=f"원주문 {orig_order_no} ({order_date}) -> {msg}",
            order_no=new_order_no,
            order_date=new_order_date,
        )
        return True, f"[{action} 완료] 주문번호 {new_order_no}: {msg}"

    except Exception as exc:
        err_msg = f"주문 {action} 오류: {exc}"
        save_order_log(
            market=market,
            side=action,
            symbol=symbol or "-",
            order_type=order_type,
            quantity=quantity,
            price=0.0 if action == "취소" else price,
            status=f"{action}실패",
            message=err_msg,
            order_no=orig_order_no,
            order_date=order_date,
        )
        return False, err_msg


# ------------------------------------------------------------
# 상단 요약 지표 + 5개 통합 메뉴 바 렌더링
# ------------------------------------------------------------
def render_header_and_menu(snapshot):
    """상단 계좌 요약 카드(원화 + 외화 병기)와 5개 통합 메뉴 버튼을 렌더링합니다."""
    if not isinstance(snapshot, dict):
        st.error("메리츠 API 응답이 올바른 형식이 아닙니다.")
        return

    deposit = snapshot.get("deposit") if isinstance(snapshot.get("deposit"), dict) else {}
    valuation = snapshot.get("valuation") if isinstance(snapshot.get("valuation"), dict) else {}
    holdings = snapshot.get("holdings")
    holdings = [item for item in holdings if isinstance(item, dict)] if isinstance(holdings, list) else []
    currencies = snapshot.get("overseas_currencies")
    currencies = [item for item in currencies if isinstance(item, dict)] if isinstance(currencies, list) else []
    overseas_holdings = snapshot.get("overseas_holdings")
    overseas_holdings = (
        [item for item in overseas_holdings if isinstance(item, dict)]
        if isinstance(overseas_holdings, list)
        else []
    )

    usd_currency = next(
        (item for item in currencies if str(item.get("crcd", "")).upper() == "USD"),
        None,
    )

    usd_cash_estimated = safe_number(usd_currency.get("estm_frcr_amt")) if usd_currency else 0.0
    usd_fx = safe_number(usd_currency.get("vltn_exrt")) if usd_currency else 0.0
    usd_cash_krw = safe_number(usd_currency.get("excl_wncr_vltn_amt")) if usd_currency else 0.0
    krw_cash = safe_number(get_krw_cash_value(valuation, deposit))

    total_assets = safe_number(valuation.get("aset_vltn_amt"))
    stock_value = safe_number(valuation.get("mksc_vltn_amt"))
    purchase_value = safe_number(valuation.get("byng_amt"))
    loan_amount = safe_number(valuation.get("loan_amt"))

    overseas_symbols = {
        str(item.get("iscd", "")).strip()
        for item in overseas_holdings
        if item.get("iscd")
    }

    overseas_purchase_usd = sum(safe_number(item.get("byov_camt")) for item in overseas_holdings)
    overseas_eval_usd = sum(safe_number(item.get("frcr_vltn_amt")) for item in overseas_holdings)
    overseas_profit_usd = sum(safe_number(item.get("vltn_prls_camt")) for item in overseas_holdings)

    overseas_purchase_krw = sum(
        safe_number(item.get("byov_camt")) * safe_number(item.get("exrt") or usd_fx)
        for item in overseas_holdings
    )
    if overseas_holdings and abs(purchase_value - overseas_purchase_krw) < 1000:
        overseas_purchase_krw = purchase_value
    domestic_purchase_krw = max(0.0, purchase_value - overseas_purchase_krw)

    overseas_eval_krw = sum(
        safe_number(item.get("vltn_amt"))
        for item in holdings
        if str(item.get("iscd", "")).strip() in overseas_symbols
    )
    if overseas_eval_krw == 0.0 and overseas_holdings:
        overseas_eval_krw = sum(
            safe_number(item.get("frcr_vltn_amt")) * safe_number(item.get("exrt") or usd_fx)
            for item in overseas_holdings
        )
    domestic_eval_krw = max(0.0, stock_value - overseas_eval_krw)

    account_profit = stock_value - purchase_value
    account_return_pct = (account_profit / purchase_value * 100) if purchase_value > 0 else None

    total_usd_assets = overseas_eval_usd + usd_cash_estimated
    total_krw_assets = domestic_eval_krw + krw_cash

    st.markdown(
        "<div style='font-size:1.15rem;font-weight:650;margin:0 0 0.25rem 0;'>"
        "메리츠증권 계좌 API를 조회하는 대시보드</div>",
        unsafe_allow_html=True,
    )

    row1_col1, row1_col2, row1_col3, row1_col4 = st.columns(4)

    with row1_col1:
        st.metric("계좌 총자산", f"₩{total_assets:,.0f}")
        st.markdown(
            f"<div style='font-size:0.72rem;color:#9ca3af;margin-top:-0.45rem;margin-bottom:0.2rem;'>"
            f"외화 ${total_usd_assets:,.2f} · 원화 ₩{total_krw_assets:,.0f}</div>",
            unsafe_allow_html=True,
        )

    with row1_col2:
        st.metric("주식 매입금액", f"₩{purchase_value:,.0f}")
        usd_buy_txt = f" (${overseas_purchase_usd:,.2f})" if overseas_purchase_usd > 0 else ""
        st.markdown(
            f"<div style='font-size:0.72rem;color:#9ca3af;margin-top:-0.45rem;margin-bottom:0.2rem;'>"
            f"해외 ₩{overseas_purchase_krw:,.0f}{usd_buy_txt} · 국내 ₩{domestic_purchase_krw:,.0f}</div>",
            unsafe_allow_html=True,
        )

    with row1_col3:
        st.metric("주식 평가금액", f"₩{stock_value:,.0f}")
        usd_eval_txt = f" (${overseas_eval_usd:,.2f})" if overseas_eval_usd > 0 else ""
        st.markdown(
            f"<div style='font-size:0.72rem;color:#9ca3af;margin-top:-0.45rem;margin-bottom:0.2rem;'>"
            f"해외 ₩{overseas_eval_krw:,.0f}{usd_eval_txt} · 국내 ₩{domestic_eval_krw:,.0f}</div>",
            unsafe_allow_html=True,
        )

    with row1_col4:
        if account_return_pct is not None:
            st.metric(
                "주식 평가손익",
                f"₩{account_profit:+,.0f}",
                delta=f"{account_return_pct:+.2f}%",
            )
        else:
            st.metric("주식 평가손익", "계산 불가")
        if overseas_holdings:
            st.markdown(
                f"<div style='font-size:0.72rem;color:#9ca3af;margin-top:-0.45rem;margin-bottom:0.2rem;'>"
                f"해외 외화손익 ${overseas_profit_usd:+,.2f}</div>",
                unsafe_allow_html=True,
            )

    row2_col1, row2_col2, row2_col3, _ = st.columns(4)

    row2_col1.metric("원화 예수금", f"₩{krw_cash:,.0f}")
    row2_col2.metric(
        "달러 예수금",
        f"${usd_cash_estimated:,.3f}",
        delta=f"₩{usd_cash_krw:,.0f} 환산",
        delta_color="off",
    )
    row2_col3.metric("대출금액", f"₩{loan_amount:,.0f}")

    if not currencies:
        st.warning(
            "외화잔고 응답이 비어 있습니다. "
            "계좌 설정 또는 API 응답 상태를 확인하세요."
        )

    menu_options = ["자산 비중", "보유 종목", "자산 변동", "종목 검색", "주식 매매"]
    if st.session_state.get("meritz_dashboard_view") not in menu_options:
        st.session_state["meritz_dashboard_view"] = "자산 비중"

    menu_cols = st.columns([1.05, 1.05, 1.05, 1.05, 1.05, 3.75])
    for idx, option in enumerate(menu_options):
        is_selected = st.session_state["meritz_dashboard_view"] == option
        if menu_cols[idx].button(
            option,
            key=f"meritz_menu_btn_{option}",
            type="primary" if is_selected else "secondary",
            use_container_width=True,
        ):
            st.session_state["meritz_dashboard_view"] = option
            st.rerun()

    st.divider()


# ------------------------------------------------------------
# 계좌 분석 뷰 (자산 비중 / 보유 종목 / 자산 변동)
# ------------------------------------------------------------
def render_account_views(snapshot, selected_view):
    """자산 비중, 보유 종목, 자산 변동 화면을 렌더링합니다."""
    if not isinstance(snapshot, dict):
        return

    deposit = snapshot.get("deposit") if isinstance(snapshot.get("deposit"), dict) else {}
    valuation = snapshot.get("valuation") if isinstance(snapshot.get("valuation"), dict) else {}
    holdings = snapshot.get("holdings") if isinstance(snapshot.get("holdings"), list) else []
    currencies = snapshot.get("overseas_currencies") if isinstance(snapshot.get("overseas_currencies"), list) else []
    overseas_holdings = (
        snapshot.get("overseas_holdings")
        if isinstance(snapshot.get("overseas_holdings"), list)
        else []
    )

    overseas_by_symbol = {
        str(item.get("iscd", "")).strip(): item
        for item in overseas_holdings
        if isinstance(item, dict) and item.get("iscd")
    }

    usd_currency = next(
        (
            item for item in currencies
            if isinstance(item, dict) and str(item.get("crcd", "")).upper() == "USD"
        ),
        None
    )
    usd_cash_krw = safe_number(usd_currency.get("excl_wncr_vltn_amt")) if usd_currency else 0.0
    krw_cash = safe_number(get_krw_cash_value(valuation, deposit))

    if selected_view == "자산 비중":
        st.subheader("전체 자산 비중")

        usd_cash_est = safe_number(usd_currency.get("estm_frcr_amt")) if usd_currency else 0.0
        total_asset_rows = []

        for item in holdings:
            if not isinstance(item, dict):
                continue

            raw_code = str(item.get("iscd", "")).strip()
            clean_code = raw_code.split(".", 1)[0].strip() if "." in raw_code else raw_code
            kor_name = str(item.get("isnm", "")).strip()
            krw_val = safe_number(item.get("vltn_amt"))

            overseas_item = (
                overseas_by_symbol.get(raw_code)
                or overseas_by_symbol.get(clean_code)
            )
            is_overseas = bool(
                overseas_item is not None
                or "." in raw_code
                or (clean_code and not clean_code.isdigit())
            )

            if is_overseas:
                display_label = clean_code or kor_name or "해외주식"
                usd_val = safe_number(overseas_item.get("frcr_vltn_amt")) if overseas_item else 0.0
                if usd_val <= 0 and usd_currency:
                    fx_rate = safe_number(usd_currency.get("vltn_exrt"))
                    if fx_rate > 0 and krw_val > 0:
                        usd_val = krw_val / fx_rate
                fx_text = f"<br>외화 평가금액: ${usd_val:,.2f}" if usd_val > 0 else ""
            else:
                display_label = kor_name or clean_code or "국내주식"
                fx_text = ""

            total_asset_rows.append({
                "자산": display_label,
                "평가금액(KRW)": krw_val,
                "외화표시": fx_text,
            })

        total_asset_rows.extend([
            {
                "자산": "원화 예수금",
                "평가금액(KRW)": krw_cash,
                "외화표시": "",
            },
            {
                "자산": "달러 예수금",
                "평가금액(KRW)": usd_cash_krw,
                "외화표시": f"<br>외화 예수금: ${usd_cash_est:,.3f}" if usd_cash_est > 0 else "",
            },
        ])

        total_asset_allocation = pd.DataFrame(total_asset_rows)
        if not total_asset_allocation.empty:
            total_asset_allocation = (
                total_asset_allocation
                .groupby("자산", dropna=False, as_index=False)
                .agg({
                    "평가금액(KRW)": "sum",
                    "외화표시": "first",
                })
            )
            total_asset_allocation = total_asset_allocation[
                total_asset_allocation["평가금액(KRW)"] > 0
            ].reset_index(drop=True)

        if not total_asset_allocation.empty:
            total_pie = px.pie(
                total_asset_allocation,
                names="자산",
                values="평가금액(KRW)",
                custom_data=["외화표시"],
                hole=0.48,
            )

            total_pie.update_traces(
                textposition="inside",
                textinfo="label+percent",
                hovertemplate=(
                    "<b>%{label}</b><br>"
                    "평가금액: ₩%{value:,.0f}<br>"
                    "자산 비중: %{percent}"
                    "%{customdata[0]}"
                    "<extra></extra>"
                ),
            )
            total_pie.update_layout(
                height=340,
                margin=dict(l=10, r=10, t=10, b=10),
                legend=dict(font=dict(size=10)),
            )

            st.plotly_chart(
                total_pie,
                use_container_width=True,
                key="meritz_total_asset_pie",
                config={
                    "displayModeBar": "hover",
                    "displaylogo": False,
                    "toImageButtonOptions": {
                        "format": "png",
                        "filename": f"메리츠_자산비중_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                        "scale": 2,
                    },
                },
            )
        else:
            st.info("비중을 표시할 자산이 없습니다.")

    elif selected_view == "자산 변동":
        st.subheader("자산 변동 추이")
        history_df = load_meritz_history()

        if history_df.empty:
            st.info(
                "아직 현재 세션에 저장된 자산 변동 기록이 없습니다. "
                "사이드바에서 '지금 저장'을 누르거나 이전 기록 백업(JSON)을 불러오세요."
            )
        else:
            period = st.selectbox(
                "조회 기간",
                options=[
                    "최근 1일", "최근 7일", "최근 30일",
                    "월별", "분기별", "반기별", "연도별", "전체 기간",
                ],
                index=7,
                key="meritz_history_period",
            )

            filtered_history = history_df.copy()
            if period in ["최근 1일", "최근 7일", "최근 30일"]:
                days = {"최근 1일": 1, "최근 7일": 7, "최근 30일": 30}[period]
                cutoff = pd.Timestamp.now(tz=history_df["조회 시각"].dt.tz)
                cutoff = cutoff - pd.Timedelta(days=days)
                filtered_history = filtered_history[
                    filtered_history["조회 시각"] >= cutoff
                ]
            elif period == "월별":
                period_options = sorted(
                    history_df["조회 시각"].dt.strftime("%Y-%m").dropna().unique().tolist()
                )
                selected_period = st.selectbox(
                    "월 선택", period_options,
                    index=len(period_options) - 1,
                    format_func=lambda value: f"{value[:4]}년 {int(value[5:7])}월",
                    key="meritz_history_month",
                )
                year, month = map(int, selected_period.split("-"))
                filtered_history = filtered_history[
                    (filtered_history["조회 시각"].dt.year == year)
                    & (filtered_history["조회 시각"].dt.month == month)
                ]
            elif period == "분기별":
                quarter_series = (
                    history_df["조회 시각"].dt.year.astype(str)
                    + "-Q"
                    + history_df["조회 시각"].dt.quarter.astype(str)
                )
                period_options = sorted(quarter_series.dropna().unique().tolist())
                selected_period = st.selectbox(
                    "분기 선택", period_options,
                    index=len(period_options) - 1,
                    format_func=lambda value: f"{value[:4]}년 {value[-1]}분기",
                    key="meritz_history_quarter",
                )
                year, quarter = selected_period.split("-Q")
                filtered_history = filtered_history[
                    (filtered_history["조회 시각"].dt.year == int(year))
                    & (filtered_history["조회 시각"].dt.quarter == int(quarter))
                ]
            elif period == "반기별":
                half_series = (
                    history_df["조회 시각"].dt.year.astype(str)
                    + "-H"
                    + history_df["조회 시각"].dt.month.map(
                        lambda month: "1" if month <= 6 else "2"
                    )
                )
                period_options = sorted(half_series.dropna().unique().tolist())
                selected_period = st.selectbox(
                    "반기 선택", period_options,
                    index=len(period_options) - 1,
                    format_func=lambda value: f"{value[:4]}년 {'상반기' if value[-1] == '1' else '하반기'}",
                    key="meritz_history_half",
                )
                year, half = selected_period.split("-H")
                if half == "1":
                    months = history_df["조회 시각"].dt.month <= 6
                else:
                    months = history_df["조회 시각"].dt.month >= 7
                filtered_history = filtered_history[
                    (filtered_history["조회 시각"].dt.year == int(year)) & months
                ]
            elif period == "연도별":
                period_options = sorted(
                    history_df["조회 시각"].dt.year.dropna().astype(int).unique().tolist()
                )
                selected_year = st.selectbox(
                    "연도 선택", period_options,
                    index=len(period_options) - 1,
                    format_func=lambda value: f"{value}년",
                    key="meritz_history_year",
                )
                filtered_history = filtered_history[
                    filtered_history["조회 시각"].dt.year == int(selected_year)
                ]

            if filtered_history.empty:
                st.info("선택한 기간에 저장된 조회 기록이 없습니다.")
            else:
                first_record = filtered_history.iloc[0]
                latest_record = filtered_history.iloc[-1]

                total_asset_change = (
                    latest_record["계좌 총자산"] - first_record["계좌 총자산"]
                )
                total_asset_change_pct = (
                    total_asset_change / first_record["계좌 총자산"] * 100
                    if first_record["계좌 총자산"] > 0 else None
                )
                metric_cols = st.columns(3)
                metric_cols[0].metric(
                    "기간 시작 총자산",
                    f"₩{first_record['계좌 총자산']:,.0f}",
                )
                metric_cols[1].metric(
                    "최근 총자산",
                    f"₩{latest_record['계좌 총자산']:,.0f}",
                )
                metric_cols[2].metric(
                    "총자산 증감",
                    f"₩{total_asset_change:+,.0f}",
                    f"{total_asset_change_pct:+.2f}%" if total_asset_change_pct is not None else "비교 불가",
                )

                history_chart = px.line(
                    filtered_history,
                    x="조회 시각",
                    y="계좌 총자산",
                    markers=True,
                    labels={
                        "value": "평가금액 (원화)",
                        "variable": "자산 항목",
                        "조회 시각": "조회 시각",
                    },
                )
                history_chart.update_layout(
                    hovermode="x unified",
                    showlegend=False,
                    yaxis_title="총자산 (원화)",
                    yaxis_tickformat=",.0f",
                    height=320,
                    margin=dict(l=10, r=10, t=10, b=10),
                )
                st.plotly_chart(
                    history_chart,
                    use_container_width=True,
                    key="meritz_asset_history_line",
                    config={
                        "displayModeBar": "hover",
                        "displaylogo": False,
                        "toImageButtonOptions": {
                            "format": "png",
                            "filename": f"메리츠_자산변동_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                            "scale": 2,
                        },
                    },
                )

                st.caption(
                    f"비교 구간: {first_record['조회 시각'].strftime('%Y-%m-%d %H:%M')} ~ "
                    f"{latest_record['조회 시각'].strftime('%Y-%m-%d %H:%M')} | "
                    "총자산 증감에는 입출금 및 환율 변동이 포함될 수 있으며, 순수 투자수익률을 의미하지 않습니다."
                )

            st.caption(
                f"세션 저장 기록: {len(filtered_history):,}건 | "
                f"전체 누적 기록: {len(history_df):,}건 (브라우저 종료 전 사이드바에서 JSON 백업 가능)"
            )

    elif selected_view == "보유 종목":
        st.markdown("#### 보유 종목")

        top_action_placeholder = st.empty()

        if holdings:
            rows = []

            for item in holdings:
                if not isinstance(item, dict):
                    continue
                symbol = str(item.get("iscd", "")).strip()
                overseas_item = overseas_by_symbol.get(symbol, {})
                krw_valuation = safe_number(item.get("vltn_amt"))
                usd_valuation = safe_number(overseas_item.get("frcr_vltn_amt"))
                implied_valuation_fx = (
                    krw_valuation / usd_valuation
                    if krw_valuation > 0 and usd_valuation > 0
                    else None
                )

                rows.append({
                    "종목코드": symbol,
                    "종목명": item.get("isnm", ""),
                    "보유수량": safe_number(item.get("rmnd_qty")),
                    "매입단가": safe_number(item.get("byng_unpr")),
                    "현재가": safe_number(item.get("psnt_prc")),
                    "달러 손익": safe_number(overseas_item.get("vltn_prls_camt")),
                    "수익률(%)": safe_number(overseas_item.get("vltn_ert")),
                    "매입금액(USD)": safe_number(overseas_item.get("byov_camt")),
                    "평가금액(USD)": safe_number(overseas_item.get("frcr_vltn_amt")),
                    "원화 손익": safe_number(item.get("profit_krw")),
                    "평가금액": safe_number(item.get("vltn_amt")),
                    "현재 환율": safe_number(overseas_item.get("exrt")),
                    "평가 환산환율": implied_valuation_fx,
                    "환산 매입환율": safe_number(overseas_item.get("buy_fx_estimated"), default=None),
                })

            api_df = pd.DataFrame(rows)

            valid_cost = api_df["매입금액(USD)"] > 0
            api_df.loc[valid_cost, "수익률(%)"] = (
                api_df.loc[valid_cost, "달러 손익"]
                / api_df.loc[valid_cost, "매입금액(USD)"] * 100
            )

            analysis_columns = [
                "종목코드", "종목명", "보유수량",
                "매입단가", "현재가",
                "달러 손익", "수익률(%)",
                "매입금액(USD)", "평가금액(USD)",
                "원화 손익", "평가금액",
            ]
            analysis_df = api_df[analysis_columns].sort_values(
                "수익률(%)", ascending=False
            ).reset_index(drop=True)

            table_height = min(420, max(170, 42 * (len(analysis_df) + 1) + 12))
            table_gen = st.session_state.get("holdings_table_gen", 0)
            selection_event = st.dataframe(
                analysis_df,
                use_container_width=True,
                height=table_height,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                key=f"holdings_select_table_{table_gen}",
                column_config={
                    "보유수량": st.column_config.NumberColumn(format="%,.4f"),
                    "매입단가": st.column_config.NumberColumn(format="$%,.4f"),
                    "현재가": st.column_config.NumberColumn(format="$%,.4f"),
                    "달러 손익": st.column_config.NumberColumn(format="$%,.2f"),
                    "수익률(%)": st.column_config.NumberColumn(format="%+.2f%%"),
                    "매입금액(USD)": st.column_config.NumberColumn(format="$%,.4f"),
                    "평가금액(USD)": st.column_config.NumberColumn(format="$%,.4f"),
                    "원화 손익": st.column_config.NumberColumn(format="₩%,.0f"),
                    "평가금액": st.column_config.NumberColumn(format="₩%,.0f"),
                },
            )

            st.caption("종목 행을 클릭하면 위쪽에 나타나는 버튼으로 '종목 검색(일봉·호가)' 또는 '주식 매매' 화면으로 바로 이동할 수 있습니다.")

            selected_rows = (
                selection_event.selection.rows
                if selection_event and hasattr(selection_event, "selection")
                else []
            )
            if selected_rows:
                picked = analysis_df.iloc[selected_rows[0]]
                raw_code = str(picked["종목코드"]).strip().upper()
                clean_code = raw_code.split(".", 1)[0] if "." in raw_code else raw_code
                kor_name = str(picked["종목명"]).strip()
                is_overseas_stock = (
                    raw_code in overseas_by_symbol
                    or clean_code in overseas_by_symbol
                    or "." in raw_code
                    or not clean_code.isdigit()
                )
                overseas_item = overseas_by_symbol.get(raw_code) or overseas_by_symbol.get(clean_code)
                order_exch_code, quote_exch_code = (
                    resolve_overseas_exchanges(raw_code, overseas_item)
                    if is_overseas_stock
                    else ("", "TJ")
                )
                display_title = f"{clean_code} ({kor_name})" if kor_name and kor_name != clean_code else clean_code

                with top_action_placeholder.container():
                    act_c1, act_c2, _ = st.columns([2.2, 2.2, 3.6])
                    with act_c1:
                        if st.button(
                            f"📊 {display_title} 일봉·호가 보기",
                            type="primary",
                            use_container_width=True,
                            key=f"holding_to_search_{table_gen}_{selected_rows[0]}",
                        ):
                            st.session_state["prefill_search"] = {
                                "market": "해외주식" if is_overseas_stock else "국내주식",
                                "symbol": clean_code,
                                "exchange_code": quote_exch_code,
                                "auto_run": True,
                            }
                            st.session_state["holdings_table_gen"] = table_gen + 1
                            st.session_state["meritz_dashboard_view"] = "종목 검색"
                            st.rerun()

                    with act_c2:
                        if st.button(
                            f"💹 {display_title} 바로 매수 / 매도",
                            use_container_width=True,
                            key=f"holding_to_trade_{table_gen}_{selected_rows[0]}",
                        ):
                            st.session_state["prefill_trade"] = {
                                "market": "해외주식 (USD)" if is_overseas_stock else "국내주식 (KRW)",
                                "symbol": clean_code,
                                "exchange_code": order_exch_code,
                                "price": round(float(picked["현재가"]), 4) if is_overseas_stock else float(picked["현재가"]),
                            }
                            st.session_state["holdings_table_gen"] = table_gen + 1
                            st.session_state["meritz_dashboard_view"] = "주식 매매"
                            st.rerun()
        else:
            st.info("API에서 조회된 보유 종목이 없습니다.")


# ------------------------------------------------------------
# 독립 실행 프래그먼트 2: 종목 검색 패널
# ------------------------------------------------------------
@st.fragment
def _render_daily_candle_chart(candles_df: pd.DataFrame, title: str, is_overseas: bool, dcpn: int = 2):
    """일봉 캔들차트 + 이동평균선 + 거래량 서브플롯을 렌더링합니다."""
    if candles_df is None or candles_df.empty:
        st.info("표시할 일봉 데이터가 없습니다.")
        return

    df = candles_df.copy().sort_values("date").reset_index(drop=True)
    df["MA5"] = df["close"].rolling(5).mean()
    df["MA20"] = df["close"].rolling(20).mean()
    df["MA60"] = df["close"].rolling(60).mean()

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.04,
        row_heights=[0.74, 0.26],
    )

    fig.add_trace(
        go.Candlestick(
            x=df["date"],
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            name="일봉",
            increasing_line_color="#ef4444",
            increasing_fillcolor="#ef4444",
            decreasing_line_color="#3b82f6",
            decreasing_fillcolor="#3b82f6",
        ),
        row=1,
        col=1,
    )

    for ma_col, color in [("MA5", "#f59e0b"), ("MA20", "#10b981"), ("MA60", "#a855f7")]:
        fig.add_trace(
            go.Scatter(
                x=df["date"],
                y=df[ma_col],
                mode="lines",
                name=ma_col,
                line=dict(width=1.2, color=color),
            ),
            row=1,
            col=1,
        )

    vol_colors = [
        "#ef4444" if c >= o else "#3b82f6"
        for c, o in zip(df["close"], df["open"])
    ]
    fig.add_trace(
        go.Bar(
            x=df["date"],
            y=df["volume"],
            name="거래량",
            marker_color=vol_colors,
            opacity=0.75,
        ),
        row=2,
        col=1,
    )

    price_fmt = f"$,.{dcpn}f" if is_overseas else "₩,.0f"
    fig.update_layout(
        title=dict(text=f"{title} 일봉 차트", font=dict(size=14)),
        height=440,
        margin=dict(l=10, r=10, t=36, b=10),
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
    )
    fig.update_yaxes(tickformat=price_fmt, row=1, col=1)
    fig.update_yaxes(tickformat=",.0f", row=2, col=1)

    st.plotly_chart(fig, use_container_width=True, key="search_daily_candlestick")


def _render_orderbook_panel(orderbook: dict, base_price: float, is_overseas: bool, dcpn: int = 2):
    """매도/매수 호가창 테이블을 렌더링합니다."""
    if not isinstance(orderbook, dict) or (not orderbook.get("asks") and not orderbook.get("bids")):
        st.info("표시할 호가 데이터가 없습니다.")
        return

    asks = sorted(orderbook.get("asks", []), key=lambda x: x["price"], reverse=True)
    bids = sorted(orderbook.get("bids", []), key=lambda x: x["price"], reverse=True)

    all_vols = [x.get("volume", 0) for x in asks + bids] or [1]
    max_vol = max(max(all_vols), 1)

    rows = []
    for item in asks:
        prc = float(item["price"])
        vol = int(item.get("volume", 0))
        diff_pct = ((prc - base_price) / base_price * 100) if base_price > 0 else 0.0
        rows.append({
            "매도잔량": vol,
            "호가": f"${prc:,.{dcpn}f}" if is_overseas else f"₩{prc:,.0f}",
            "등락률": f"{diff_pct:+.2f}%",
            "매수잔량": 0,
        })

    for item in bids:
        prc = float(item["price"])
        vol = int(item.get("volume", 0))
        diff_pct = ((prc - base_price) / base_price * 100) if base_price > 0 else 0.0
        rows.append({
            "매도잔량": 0,
            "호가": f"${prc:,.{dcpn}f}" if is_overseas else f"₩{prc:,.0f}",
            "등락률": f"{diff_pct:+.2f}%",
            "매수잔량": vol,
        })

    ob_df = pd.DataFrame(rows)
    st.markdown("##### 호가창")
    st.dataframe(
        ob_df,
        use_container_width=True,
        hide_index=True,
        height=min(420, 38 * (len(ob_df) + 1) + 10),
        column_config={
            "매도잔량": st.column_config.ProgressColumn(
                "매도잔량",
                format="%d",
                min_value=0,
                max_value=max_vol,
            ),
            "매수잔량": st.column_config.ProgressColumn(
                "매수잔량",
                format="%d",
                min_value=0,
                max_value=max_vol,
            ),
        },
    )

    tot_ask = sum(x.get("volume", 0) for x in asks)
    tot_bid = sum(x.get("volume", 0) for x in bids)
    t1, t2 = st.columns(2)
    t1.metric("총 매도잔량", f"{tot_ask:,}주")
    t2.metric("총 매수잔량", f"{tot_bid:,}주")


@st.fragment
def render_stock_search_panel():
    """국내주식 및 해외주식 현재가 + 일봉 차트 + 호가창 검색"""
    st.subheader("종목 시세 · 일봉 · 호가 검색")

    prefill_search = st.session_state.pop("prefill_search", None)
    auto_run_search = False
    if isinstance(prefill_search, dict):
        target_mkt = prefill_search.get("market", "해외주식")
        st.session_state["search_market_select"] = target_mkt
        if target_mkt == "해외주식":
            st.session_state["search_overseas_exch"] = prefill_search.get("exchange_code", "OQ")
            st.session_state["search_overseas_symbol"] = prefill_search.get("symbol", "")
        else:
            st.session_state["search_domestic_div"] = prefill_search.get("exchange_code", "TJ")
            st.session_state["search_domestic_symbol"] = prefill_search.get("symbol", "")
        auto_run_search = bool(prefill_search.get("auto_run", False))

    c_mkt, c_sub, c_sym, c_btn = st.columns([1.3, 1.7, 2.0, 1.0])
    with c_mkt:
        search_market = st.selectbox(
            "시장 구분",
            options=["해외주식", "국내주식"],
            key="search_market_select",
        )

    if search_market == "해외주식":
        with c_sub:
            exch_keys = list(QUOTE_OVERSEAS_EXCHANGES.keys())
            search_exch = st.selectbox(
                "거래소",
                options=exch_keys,
                index=0,
                format_func=lambda k: QUOTE_OVERSEAS_EXCHANGES[k],
                key="search_overseas_exch",
            )
        with c_sym:
            search_symbol = st.text_input(
                "종목 심볼",
                value="AAPL",
                placeholder="예: AAPL, SPYM, 00700",
                key="search_overseas_symbol",
            ).strip().upper()
    else:
        with c_sub:
            dom_keys = list(QUOTE_DOMESTIC_MARKETS.keys())
            search_dom_div = st.selectbox(
                "시세 시장",
                options=dom_keys,
                index=0,
                format_func=lambda k: QUOTE_DOMESTIC_MARKETS[k],
                key="search_domestic_div",
            )
        with c_sym:
            search_symbol = st.text_input(
                "종목코드 (6자리)",
                value="005930",
                placeholder="예: 005930 또는 A005930",
                key="search_domestic_symbol",
            ).strip().upper()

    with c_btn:
        st.markdown("<div style='height:1.72rem;'></div>", unsafe_allow_html=True)
        do_search = st.button(
            "현재가 조회",
            type="primary",
            use_container_width=True,
            key="search_submit_btn",
        )

    if do_search or auto_run_search:
        if not search_symbol:
            st.warning("조회할 종목코드 또는 심볼을 입력하세요.")
        else:
            try:
                creds = get_user_credentials()
                with st.spinner("시세 · 일봉 · 호가를 조회하고 있습니다..."):
                    if search_market == "해외주식":
                        quote_data = meritz_api.get_overseas_price(
                            creds=creds,
                            symbol=search_symbol,
                            exchange_code=search_exch,
                        )
                        candles_data = meritz_api.get_overseas_daily_chart(
                            creds=creds,
                            symbol=search_symbol,
                            exchange_code=search_exch,
                        )
                        orderbook_data = meritz_api.get_overseas_orderbook(
                            creds=creds,
                            symbol=search_symbol,
                            exchange_code=search_exch,
                        )
                    else:
                        quote_data = meritz_api.get_domestic_price(
                            creds=creds,
                            symbol=search_symbol,
                            market_div_code=search_dom_div,
                        )
                        candles_data = meritz_api.get_domestic_daily_chart(
                            creds=creds,
                            symbol=search_symbol,
                            market_div_code=search_dom_div,
                        )
                        orderbook_data = meritz_api.get_domestic_orderbook(
                            creds=creds,
                            symbol=search_symbol,
                            market_div_code=search_dom_div,
                        )

                st.session_state["search_last_result"] = quote_data
                st.session_state["search_last_market"] = search_market
                st.session_state["search_last_candles"] = candles_data
                st.session_state["search_last_orderbook"] = orderbook_data
            except Exception as exc:
                st.error(f"시세 조회 오류: {exc}")

    data = st.session_state.get("search_last_result")
    res_market = st.session_state.get("search_last_market")
    candles_df = st.session_state.get("search_last_candles")
    orderbook_data = st.session_state.get("search_last_orderbook")

    if not data:
        st.info("사이드바에 API 키를 입력한 뒤, 시장과 종목코드를 선택해 '현재가 조회' 버튼을 누르세요.")
        return

    st.divider()

    if res_market == "해외주식":
        ticker = str(data.get("iscd", "")).strip()
        kor_name = str(data.get("kor_isnm", "")).strip()
        eng_name = str(data.get("eng_isnm", "")).strip()
        crnc = str(data.get("crnc_code", "USD")).strip() or "USD"
        dcpn = int(safe_number(data.get("dcpn_cnt"), default=2))
        dcpn = max(0, min(6, dcpn))

        prpr = safe_number(data.get("prpr"))
        unch_prpr = safe_number(data.get("unch_prpr"))
        prdy_vrss = safe_number(data.get("prdy_vrss"))
        prdy_ctrt = safe_number(data.get("prdy_ctrt"))
        sign_code = str(data.get("prdy_vrss_sign", "")).strip()
        sign_text = PRDY_SIGN_LABELS.get(sign_code, "")

        exch_used = data.get("_queried_exchange", "OQ")
        order_exch_code = data.get("_order_exchange_code", "0537")

        st.markdown(
            f"#### {kor_name or eng_name or ticker} ({ticker}) "
            f"<span style='font-size:0.82rem;color:#9ca3af;font-weight:400;'>"
            f"{eng_name} · {QUOTE_OVERSEAS_EXCHANGES.get(exch_used, exch_used)}"
            f"</span>",
            unsafe_allow_html=True,
        )

        curr_prefix = "$" if crnc == "USD" else f"{crnc} "
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("현재가", f"{curr_prefix}{prpr:,.{dcpn}f}", delta=f"₩{unch_prpr:,.0f}" if unch_prpr > 0 else None, delta_color="off")
        m2.metric("전일대비", f"{sign_text} {curr_prefix}{abs(prdy_vrss):,.{dcpn}f}", delta=f"{prdy_ctrt:+.2f}%")
        m3.metric("누적거래량", f"{int(safe_number(data.get('acml_vol'))):,}주")
        m4.metric("52주 최고 / 최저", f"{curr_prefix}{safe_number(data.get('52_week_hgpr')):,.{dcpn}f} / {safe_number(data.get('52_week_lwpr')):,.{dcpn}f}")

        chart_col, ob_col = st.columns([1.85, 1.15])
        with chart_col:
            _render_daily_candle_chart(candles_df, f"{kor_name or ticker} ({ticker})", is_overseas=True, dcpn=dcpn)
        with ob_col:
            _render_orderbook_panel(orderbook_data, base_price=safe_number(data.get("prdy_clpr")) or prpr, is_overseas=True, dcpn=dcpn)

        st.divider()
        go_col1, _ = st.columns([2.2, 5.8])
        if go_col1.button(
            f"'{ticker}' 바로 매수 / 매도하기 →",
            type="primary",
            use_container_width=True,
            key="search_to_trade_overseas_btn",
        ):
            st.session_state["prefill_trade"] = {
                "market": "해외주식 (USD)",
                "symbol": ticker,
                "exchange_code": order_exch_code,
                "price": round(prpr, 4),
            }
            st.session_state["meritz_dashboard_view"] = "주식 매매"
            st.rerun()

    else:
        shrn_iscd = str(data.get("shrn_iscd", "")).strip()
        kor_name = str(data.get("kor_isnm", "")).strip()
        stck_prpr = safe_number(data.get("stck_prpr"))
        prdy_vrss = safe_number(data.get("prdy_vrss"))
        prdy_ctrt = safe_number(data.get("prdy_ctrt"))
        sign_code = str(data.get("prdy_vrss_sign", "")).strip()
        sign_text = PRDY_SIGN_LABELS.get(sign_code, "")

        st.markdown(f"#### {kor_name or shrn_iscd} ({shrn_iscd})")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("현재가", f"₩{stck_prpr:,.0f}")
        m2.metric("전일대비", f"{sign_text} ₩{abs(prdy_vrss):,.0f}", delta=f"{prdy_ctrt:+.2f}%")
        m3.metric("누적거래량", f"{int(safe_number(data.get('acml_vol'))):,}주")
        m4.metric("상한 / 하한", f"₩{safe_number(data.get('mxpr')):,.0f} / ₩{safe_number(data.get('llam')):,.0f}")

        chart_col, ob_col = st.columns([1.85, 1.15])
        with chart_col:
            _render_daily_candle_chart(candles_df, f"{kor_name or shrn_iscd} ({shrn_iscd})", is_overseas=False, dcpn=0)
        with ob_col:
            _render_orderbook_panel(orderbook_data, base_price=stck_prpr - prdy_vrss, is_overseas=False, dcpn=0)

        st.divider()
        go_col1, _ = st.columns([2.2, 5.8])
        if go_col1.button(
            f"'{kor_name or shrn_iscd}' 바로 매수 / 매도하기 →",
            type="primary",
            use_container_width=True,
            key="search_to_trade_domestic_btn",
        ):
            st.session_state["prefill_trade"] = {
                "market": "국내주식 (KRW)",
                "symbol": shrn_iscd,
                "exchange_code": "",
                "price": float(stck_prpr),
            }
            st.session_state["meritz_dashboard_view"] = "주식 매매"
            st.rerun()


# ------------------------------------------------------------
# 독립 실행 프래그먼트 3: 주식 매매 / 정정 / 취소 패널
# ------------------------------------------------------------
@st.fragment
def render_trading_panel():
    """
    상단 대시보드의 자동 조회 주기와 완전히 독립적으로 동작하는 매매 패널입니다.
    신규 매수/매도(지정가·시장가·LOO·LOC·MOO·MOC) 및 기존 주문 정정/취소를 지원합니다.
    """
    snapshot = st.session_state.get("meritz_snapshot") or {}
    valuation = snapshot.get("valuation") if isinstance(snapshot.get("valuation"), dict) else {}
    deposit = snapshot.get("deposit") if isinstance(snapshot.get("deposit"), dict) else {}
    currencies = snapshot.get("overseas_currencies") if isinstance(snapshot.get("overseas_currencies"), list) else []
    holdings = snapshot.get("holdings") if isinstance(snapshot.get("holdings"), list) else []

    usd_currency = next(
        (item for item in currencies if isinstance(item, dict) and str(item.get("crcd", "")).upper() == "USD"),
        None,
    )
    usd_cash = safe_number(usd_currency.get("estm_frcr_amt")) if usd_currency else 0.0
    krw_cash = safe_number(get_krw_cash_value(valuation, deposit))

    prefill = st.session_state.pop("prefill_trade", None)
    if isinstance(prefill, dict):
        st.session_state["trade_panel_mode"] = "신규 주문 (매수/매도)"
        st.session_state["trade_market"] = prefill.get("market", "해외주식 (USD)")
        st.session_state["trade_preset_symbol"] = "직접 입력"
        st.session_state["prefill_symbol_val"] = prefill.get("symbol", "")
        st.session_state["prefill_exch_val"] = prefill.get("exchange_code", "0537")
        st.session_state["prefill_price_val"] = float(prefill.get("price", 0.0))

    holding_map = {}
    for item in holdings:
        if isinstance(item, dict) and item.get("iscd"):
            raw_code = str(item.get("iscd")).strip().upper()
            clean_code = raw_code.split(".", 1)[0] if "." in raw_code else raw_code
            exch_code, _ = resolve_overseas_exchanges(raw_code, item)
            name = str(item.get("isnm", "")).strip()
            qty = safe_number(item.get("rmnd_qty"))
            cur_price = safe_number(item.get("psnt_prc"))
            label = f"{clean_code} ({name}) · 보유 {qty:,.4g}주" if name else f"{clean_code} · 보유 {qty:,.4g}주"
            holding_map[label] = {
                "symbol": clean_code,
                "exchange_code": exch_code,
                "name": name,
                "qty": qty,
                "price": cur_price,
            }

    title_col, mode_col, info_col = st.columns([2.2, 3.3, 4.5])
    with title_col:
        st.subheader("주식 매매")
    with mode_col:
        trade_mode = st.radio(
            "거래 모드",
            options=["신규 주문 (매수/매도)", "주문 정정 / 취소"],
            horizontal=True,
            label_visibility="collapsed",
            key="trade_panel_mode",
        )
    with info_col:
        st.markdown(
            f"<div style='text-align:right;font-size:0.78rem;color:#9ca3af;padding-top:0.25rem;'>"
            f"예수금 · 원화 <b>₩{krw_cash:,.0f}</b> | 달러 <b>${usd_cash:,.3f}</b>"
            f"</div>",
            unsafe_allow_html=True,
        )

    st.divider()

    market_like_types = ("시장가", "MOO (장개시시장가)", "MOC (장마감시장가)")
    us_buy_types = [
        "지정가",
        "시장가",
        "LOO (장개시지정가)",
        "LOC (장마감지정가)",
    ]
    us_sell_types = [
        "지정가",
        "시장가",
        "LOO (장개시지정가)",
        "LOC (장마감지정가)",
        "MOO (장개시시장가)",
        "MOC (장마감시장가)",
    ]

    # ========================================================
    # 모드 A: 신규 매수 / 매도 주문
    # ========================================================
    if trade_mode == "신규 주문 (매수/매도)":
        col1, col2, col3 = st.columns([1.3, 1.1, 2.6])

        with col1:
            market = st.selectbox(
                "시장 구분",
                options=["해외주식 (USD)", "국내주식 (KRW)"],
                key="trade_market",
            )

        with col2:
            side = st.selectbox(
                "매매 구분",
                options=["매수", "매도"],
                key="trade_side",
            )

        with col3:
            quick_options = ["직접 입력"] + list(holding_map.keys())
            selected_preset = st.selectbox(
                "보유 종목 선택",
                options=quick_options,
                key="trade_preset_symbol",
            )

        is_overseas = market.startswith("해외")
        currency_unit = "$" if is_overseas else "₩"

        preset_info = holding_map.get(selected_preset)
        if preset_info:
            default_symbol = preset_info["symbol"]
            default_price = preset_info["price"]
            default_exch = preset_info["exchange_code"]
        else:
            default_symbol = st.session_state.get("prefill_symbol_val", "")
            default_price = float(st.session_state.get("prefill_price_val", 0.0))
            default_exch = st.session_state.get("prefill_exch_val", "0537")

        if is_overseas:
            col_exch, col_otype, col_sym, col_qty, col_prc, col_est = st.columns([1.2, 1.5, 1.1, 1.1, 1.2, 1.4])
            exch_keys = list(OVERSEAS_EXCHANGES.keys())
            default_exch_idx = exch_keys.index(default_exch) if default_exch in exch_keys else 1
            with col_exch:
                exchange_code = st.selectbox(
                    "거래소",
                    options=exch_keys,
                    index=default_exch_idx,
                    format_func=lambda k: OVERSEAS_EXCHANGES[k],
                    key=f"trade_exch_{selected_preset}_{default_exch}",
                )
            is_us_exchange = exchange_code in ("0537", "0321", "0066")
            if is_us_exchange:
                order_type_options = us_buy_types if side == "매수" else us_sell_types
            else:
                order_type_options = ["지정가", "시장가"]
        else:
            exchange_code = ""
            order_type_options = ["지정가", "시장가"]
            col_otype, col_sym, col_qty, col_prc, col_est = st.columns([1.3, 1.4, 1.2, 1.3, 1.6])

        with col_otype:
            order_type = st.selectbox(
                "주문 유형",
                options=order_type_options,
                key=f"trade_order_type_{is_overseas}_{exchange_code}_{side}",
            )

        is_market_like = order_type in market_like_types

        with col_sym:
            raw_sym_text = st.text_input(
                "종목코드",
                value=default_symbol,
                placeholder="예: AAPL 또는 005930",
                key=f"trade_symbol_{selected_preset}_{default_symbol}",
            ).strip().upper()
            symbol_input = raw_sym_text.split(".", 1)[0] if (is_overseas and "." in raw_sym_text) else raw_sym_text

        with col_qty:
            quantity = st.number_input(
                "주문 수량",
                min_value=0.0,
                value=1.0,
                step=1.0,
                format="%.4f" if is_overseas else "%.0f",
                key="trade_quantity",
            )

        with col_prc:
            price = st.number_input(
                f"주문 단가 ({currency_unit})",
                min_value=0.0,
                value=float(default_price),
                step=0.01 if is_overseas else 100.0,
                format="%.4f" if is_overseas else "%.0f",
                disabled=is_market_like,
                key=f"trade_price_{selected_preset}_{default_symbol}_{order_type}",
            )

        ref_price = default_price if is_market_like else price
        estimated_amount = quantity * ref_price
        with col_est:
            if is_market_like:
                est_sub = f" (추정 ${estimated_amount:,.2f})" if (is_overseas and estimated_amount > 0) else ""
                st.metric("예상 주문금액", f"시장가 체결{est_sub}")
            else:
                formatted_est = f"${estimated_amount:,.2f}" if is_overseas else f"₩{estimated_amount:,.0f}"
                st.metric("예상 주문금액", formatted_est)

        if side == "매도" and preset_info and quantity > preset_info["qty"]:
            st.warning(f"입력 수량({quantity:g})이 현재 보유 수량({preset_info['qty']:g})보다 많습니다.")
        elif side == "매수" and estimated_amount > 0:
            available = usd_cash if is_overseas else krw_cash
            if estimated_amount > available:
                st.warning("예상(추정) 주문금액이 현재 조회된 예수금을 초과합니다.")

        action_col1, action_col2, action_col3, action_col4 = st.columns([2.1, 1.3, 1.4, 1.1])
        with action_col1:
            confirm_live_order = st.checkbox(
                "실계좌 주문 실행 확인",
                value=False,
                key="trade_confirm_live",
            )
        with action_col2:
            warn_confirm = st.checkbox(
                "경고주문 확인(Y)",
                value=False,
                key="trade_warn_confirm",
            )
        with action_col3:
            order_btn_label = f"{symbol_input or '종목'} {side} 주문 실행"
            submit_clicked = st.button(
                order_btn_label,
                type="primary",
                disabled=(not confirm_live_order or not symbol_input or quantity <= 0),
                use_container_width=True,
                key="trade_submit_btn",
            )
        with action_col4:
            if st.button("이력 새로고침", use_container_width=True, key="trade_refresh_log_btn_new"):
                st.rerun(scope="fragment")

        if submit_clicked:
            if not is_market_like and price <= 0:
                st.error(f"{order_type} 주문은 주문 단가를 0보다 크게 입력해야 합니다.")
            else:
                with st.spinner("주문을 전송하고 있습니다..."):
                    success, result_msg = execute_meritz_order(
                        market=market,
                        side=side,
                        symbol=symbol_input,
                        order_type=order_type,
                        quantity=quantity,
                        price=0.0 if is_market_like else price,
                        exchange_code=exchange_code,
                        warn_confirm=warn_confirm,
                    )
                if success:
                    st.success(f"[{side}] {symbol_input} {quantity:g}주 ({order_type}) 주문 처리 완료: {result_msg}")
                else:
                    st.error(result_msg)

    # ========================================================
    # 모드 B: 기존 주문 정정 / 취소
    # ========================================================
    else:
        recent_df = load_recent_orders(limit=30)
        valid_order_records = {}
        if not recent_df.empty:
            for _, r in recent_df.iterrows():
                ono = str(r["주문번호"]).strip()
                if ono and r["상태"] in ("접수완료", "정정완료"):
                    label = (
                        f"[{ono}] {r['주문시각'][:10]} · {r['구분']} · {r['주문유형']} · "
                        f"{r['종목코드']} {r['수량']:g}주 @ {r['주문단가']:g}"
                    )
                    if label not in valid_order_records:
                        valid_order_records[label] = r.to_dict()

        mc1, mc2, mc3 = st.columns([1.1, 1.3, 3.6])
        with mc1:
            mc_action = st.selectbox(
                "처리 구분",
                options=["정정", "취소"],
                key="mc_action",
            )
        with mc2:
            mc_market = st.selectbox(
                "시장 구분",
                options=["해외주식 (USD)", "국내주식 (KRW)"],
                key="mc_market",
            )
        with mc3:
            preset_order_labels = ["직접 입력"] + list(valid_order_records.keys())
            selected_order_label = st.selectbox(
                "최근 접수 주문 불러오기 (자동 입력)",
                options=preset_order_labels,
                key="mc_preset_order",
            )

        selected_rec = valid_order_records.get(selected_order_label)
        is_mc_overseas = mc_market.startswith("해외")
        mc_currency_unit = "$" if is_mc_overseas else "₩"

        ny_tz = ZoneInfo("America/New_York")
        kst_tz = ZoneInfo("Asia/Seoul")
        default_odate = (
            datetime.now(ny_tz).strftime("%Y%m%d")
            if is_mc_overseas
            else datetime.now(kst_tz).strftime("%Y%m%d")
        )
        if selected_rec:
            saved_odate = str(selected_rec.get("주문일자") or "").strip()
            if len(saved_odate) == 8 and saved_odate.isdigit():
                default_odate = saved_odate
            elif selected_rec.get("주문시각"):
                try:
                    rec_dt = datetime.strptime(
                        str(selected_rec["주문시각"])[:19], "%Y-%m-%d %H:%M:%S"
                    ).replace(tzinfo=kst_tz)
                    default_odate = (
                        rec_dt.astimezone(ny_tz).strftime("%Y%m%d")
                        if is_mc_overseas
                        else rec_dt.strftime("%Y%m%d")
                    )
                except ValueError:
                    pass

        default_ono = str(selected_rec["주문번호"]).strip() if selected_rec else ""
        default_mc_sym = str(selected_rec["종목코드"]).strip() if selected_rec else ""
        default_mc_qty = float(selected_rec["수량"]) if selected_rec and float(selected_rec["수량"]) > 0 else 1.0
        default_mc_prc = float(selected_rec["주문단가"]) if selected_rec else 0.0

        mc_type_options = us_sell_types if is_mc_overseas else ["지정가", "시장가"]
        rec_otype = str(selected_rec.get("주문유형", "지정가")).strip() if selected_rec else "지정가"
        default_otype_idx = mc_type_options.index(rec_otype) if rec_otype in mc_type_options else 0

        f_date, f_ono, f_sym, f_otype, f_qty, f_prc = st.columns([1.2, 1.3, 1.0, 1.4, 1.0, 1.1])
        with f_date:
            mc_order_date = st.text_input(
                "주문일자 (YYYYMMDD)",
                value=default_odate,
                max_chars=8,
                placeholder="예: 20261211",
                key=f"mc_odate_{selected_order_label}_{is_mc_overseas}",
            ).strip()
        with f_ono:
            orig_order_no = st.text_input(
                "원주문번호",
                value=default_ono,
                placeholder="예: 3006404",
                key=f"mc_ono_{selected_order_label}",
            ).strip()
        with f_sym:
            mc_symbol = st.text_input(
                "종목코드 (참고용)",
                value=default_mc_sym,
                placeholder="예: SPYM",
                key=f"mc_sym_{selected_order_label}",
            ).strip().upper()
        with f_otype:
            mc_order_type = st.selectbox(
                "주문 유형",
                options=mc_type_options,
                index=default_otype_idx,
                key=f"mc_order_type_{selected_order_label}_{is_mc_overseas}",
            )

        is_mc_market_like = mc_order_type in market_like_types

        with f_qty:
            mc_qty = st.number_input(
                f"{mc_action} 수량",
                min_value=0.0,
                value=default_mc_qty,
                step=1.0,
                format="%.4f" if is_mc_overseas else "%.0f",
                key=f"mc_qty_{selected_order_label}",
            )
        with f_prc:
            mc_price = st.number_input(
                f"정정 단가 ({mc_currency_unit})",
                min_value=0.0,
                value=default_mc_prc,
                step=0.01 if is_mc_overseas else 100.0,
                format="%.4f" if is_mc_overseas else "%.0f",
                disabled=(mc_action == "취소" or is_mc_market_like),
                key=f"mc_prc_{selected_order_label}_{mc_action}_{mc_order_type}",
            )

        act1, act2, act3, act4 = st.columns([2.1, 1.3, 1.4, 1.1])
        with act1:
            confirm_mc = st.checkbox(
                f"실계좌 주문 {mc_action} 확인",
                value=False,
                key="mc_confirm_live",
            )
        with act2:
            mc_warn_confirm = st.checkbox(
                "경고주문 확인(Y)",
                value=False,
                key="mc_warn_confirm",
            )
        with act3:
            mc_btn_disabled = (not confirm_mc or not orig_order_no or len(mc_order_date) != 8 or mc_qty <= 0)
            mc_clicked = st.button(
                f"주문 {mc_action} 실행",
                type="primary",
                disabled=mc_btn_disabled,
                use_container_width=True,
                key="mc_submit_btn",
            )
        with act4:
            if st.button("이력 새로고침", use_container_width=True, key="trade_refresh_log_btn_mc"):
                st.rerun(scope="fragment")

        if mc_clicked:
            if mc_action == "정정" and not is_mc_market_like and mc_price <= 0:
                st.error(f"{mc_order_type} 정정 시에는 단가를 0보다 크게 입력해야 합니다.")
            else:
                with st.spinner(f"주문 {mc_action} 요청을 전송하고 있습니다..."):
                    success, result_msg = execute_meritz_modify_or_cancel(
                        action=mc_action,
                        market=mc_market,
                        orig_order_no=orig_order_no,
                        symbol=mc_symbol,
                        order_type=mc_order_type,
                        quantity=mc_qty,
                        price=0.0 if is_mc_market_like else mc_price,
                        order_date=mc_order_date,
                        warn_confirm=mc_warn_confirm,
                    )
                if success:
                    st.success(result_msg)
                else:
                    st.error(result_msg)

    recent_orders_df = load_recent_orders(limit=15)
    if not recent_orders_df.empty:
        with st.expander("최근 주문 이력 (현재 세션 기록)", expanded=False):
            st.dataframe(recent_orders_df, use_container_width=True, hide_index=True)


# ------------------------------------------------------------
# 사이드바 설정 (사용자별 API 인증 / 조회 / JSON 백업·복원)
# ------------------------------------------------------------
with st.sidebar:
    st.header("메리츠증권 API 인증")
    with st.expander("API 키 설정", expanded=not has_valid_credentials()):
        st.caption("입력한 키는 서버에 저장되지 않고 현재 브라우저 세션에만 임시 보관됩니다.")
        st.text_input("APP KEY", type="password", key="user_app_key")
        st.text_input("APP SECRET", type="password", key="user_app_secret")
        if st.button("인증 정보 및 세션 초기화", use_container_width=True):
            for k in (
                "user_app_key",
                "user_app_secret",
                "_session_virtual_mac",
                "meritz_snapshot",
                "meritz_fetched_at",
                "meritz_last_saved_at",
                "meritz_last_save_attempt_at",
                "session_snapshots",
                "session_orders",
                "search_last_result",
                "search_last_candles",
                "search_last_orderbook",
            ):
                st.session_state.pop(k, None)
            st.rerun()

    st.divider()
    st.header("계좌 조회 및 기록")

    if st.button("지금 조회", type="primary", use_container_width=True, disabled=not has_valid_credentials()):
        fetch_meritz_account(show_success=True)

    if st.button("지금 저장", use_container_width=True, disabled=st.session_state.get("meritz_snapshot") is None):
        store_current_meritz_snapshot(show_success=True)

    with st.expander("기록 백업 / 불러오기 (JSON)", expanded=False):
        st.caption("브라우저를 닫으면 세션 기록이 초기화되므로, 필요한 경우 JSON 파일로 내 PC에 백업하세요.")
        st.download_button(
            label="내 기록 백업 다운로드 (.json)",
            data=build_backup_json(),
            file_name=f"meritz_session_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            use_container_width=True,
        )
        uploaded_backup = st.file_uploader(
            "이전 백업 파일 불러오기",
            type=["json"],
            key="session_backup_uploader",
        )
        if uploaded_backup is not None:
            file_sig = f"{uploaded_backup.name}_{uploaded_backup.size}"
            if st.session_state.get("_last_restored_sig") != file_sig:
                try:
                    snap_cnt, ord_cnt = restore_backup_json(uploaded_backup.getvalue())
                    st.session_state["_last_restored_sig"] = file_sig
                    st.success(f"복원 완료: 자산 스냅샷 {snap_cnt}건, 주문 이력 {ord_cnt}건")
                    st.rerun()
                except Exception as exc:
                    st.error(f"백업 복원 실패: {exc}")

    st.divider()
    st.subheader("자동 조회")

    auto_fetch_enabled = st.checkbox(
        "자동 조회 사용",
        value=False,
        disabled=not has_valid_credentials(),
        key="meritz_auto_fetch_enabled",
    )
    fetch_interval = st.selectbox(
        "조회 주기",
        options=[1, 3, 5, 10, 30],
        index=1,
        format_func=lambda minutes: f"{minutes}분",
        disabled=not auto_fetch_enabled,
        key="meritz_auto_fetch_interval",
    )

    st.divider()
    st.subheader("자동 저장")

    auto_save_enabled = st.checkbox(
        "자동 저장 사용",
        value=False,
        disabled=not has_valid_credentials(),
        key="meritz_auto_save_enabled",
    )
    save_interval_hours = st.selectbox(
        "저장 주기",
        options=[1, 3, 6, 12, 24],
        index=0,
        format_func=lambda hours: f"{hours}시간",
        disabled=not auto_save_enabled,
        key="meritz_auto_save_interval_hours",
    )

    @st.fragment(run_every="5s")
    def render_sidebar_status():
        last_fetch_value = st.session_state.get("meritz_fetched_at")
        if last_fetch_value:
            try:
                last_fetch_display = datetime.fromisoformat(last_fetch_value).strftime("%Y-%m-%d %H:%M:%S")
            except (TypeError, ValueError):
                last_fetch_display = str(last_fetch_value)
            st.caption(f"마지막 조회: {last_fetch_display}")

        last_save_value = st.session_state.get("meritz_last_saved_at") or st.session_state.get("meritz_last_save_attempt_at")
        if last_save_value:
            try:
                last_save_display = datetime.fromisoformat(last_save_value).strftime("%Y-%m-%d %H:%M:%S")
            except (TypeError, ValueError):
                last_save_display = str(last_save_value)
            st.caption(f"마지막 저장: {last_save_display}")

        sidebar_usd_fx = get_usd_fx_rate(st.session_state.get("meritz_snapshot"))
        if sidebar_usd_fx > 0:
            st.caption(f"외화잔고 API 평가환율: ₩{sidebar_usd_fx:,.4f} / USD")

    render_sidebar_status()


# ------------------------------------------------------------
# 독립 실행 프래그먼트 1: 실시간 계좌 요약 및 계좌 분석 탭
# ------------------------------------------------------------
dashboard_run_every = (
    f"{fetch_interval}m"
    if (auto_fetch_enabled and has_valid_credentials())
    else ("1m" if (auto_save_enabled and has_valid_credentials()) else None)
)


@st.fragment(run_every=dashboard_run_every)
def render_live_dashboard_fragment():
    """
    설정된 주기에 따라 상단 계좌 요약 및 계좌 분석 탭(자산 비중/보유 종목/자산 변동)을 갱신합니다.
    '종목 검색'과 '주식 매매' 탭은 아래 독립 프래그먼트에서 실행되므로 입력 중 멈추지 않습니다.
    """
    if st.session_state.get("meritz_auto_fetch_enabled", False) and has_valid_credentials():
        interval_sec = st.session_state.get("meritz_auto_fetch_interval", 3) * 60
        last_fetch_str = st.session_state.get("meritz_fetched_at")
        try:
            last_fetch_dt = datetime.fromisoformat(last_fetch_str) if last_fetch_str else None
        except (TypeError, ValueError):
            last_fetch_dt = None

        now = datetime.now().astimezone()
        fetch_due = (
            last_fetch_dt is None
            or (now - last_fetch_dt).total_seconds() >= max(10, interval_sec - 2)
        )

        if fetch_due:
            if fetch_meritz_account(show_success=False):
                st.toast("메리츠 계좌 자동 조회가 완료됐습니다.")

    if st.session_state.get("meritz_auto_save_enabled", False) and st.session_state.get("meritz_snapshot") is not None:
        save_hours = st.session_state.get("meritz_auto_save_interval_hours", 1)
        last_attempt_str = st.session_state.get("meritz_last_save_attempt_at")
        try:
            last_attempt_dt = datetime.fromisoformat(last_attempt_str) if last_attempt_str else None
        except (TypeError, ValueError):
            last_attempt_dt = None

        now = datetime.now().astimezone()
        save_due = (
            last_attempt_dt is None
            or (now - last_attempt_dt).total_seconds() >= save_hours * 3600
        )

        if save_due:
            if store_current_meritz_snapshot(show_success=False):
                st.toast("자동 저장 주기에 도달해 세션 기록에 저장했습니다.")

    selected_view = st.session_state.get("meritz_dashboard_view", "자산 비중")

    if st.session_state["meritz_snapshot"] is not None:
        render_header_and_menu(st.session_state["meritz_snapshot"])
        if selected_view in ("자산 비중", "보유 종목", "자산 변동"):
            render_account_views(st.session_state["meritz_snapshot"], selected_view)
    else:
        if not has_valid_credentials():
            st.info("좌측 사이드바에서 본인의 메리츠증권 APP KEY와 APP SECRET을 먼저 입력하세요.")
        else:
            st.info("사이드바의 '지금 조회' 버튼을 누르면 실계좌 정보가 표시됩니다.")


# ------------------------------------------------------------
# 메인 레이아웃 배치
# ------------------------------------------------------------
render_live_dashboard_fragment()

active_tab = st.session_state.get("meritz_dashboard_view", "자산 비중")
if active_tab == "종목 검색":
    render_stock_search_panel()
elif active_tab == "주식 매매":
    render_trading_panel()

st.divider()

st.caption(
    "보안 안내: 입력한 API 키와 계좌 데이터는 서버 디스크에 저장되지 않고 현재 브라우저 세션(메모리)에서만 처리됩니다. "
    "기록 보존이 필요할 경우 사이드바의 JSON 백업 기능을 이용하세요."
)