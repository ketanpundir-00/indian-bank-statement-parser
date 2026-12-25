"""Indian bank statement parser (extracted from ClearLedger)."""
import json
import os
import sys

import pandas as pd


BANK_SIGNATURES = {
    "hdfc":   ["Narration", "Withdrawal Amt.", "Deposit Amt.", "Closing Balance"],
    "sbi":    ["Ref No./Cheque No.", "Debit", "Credit", "Balance"],
    "icici":  ["Transaction Date", "Value Date", "Withdrawals", "Deposits", "Available Balance"],
    "axis":   ["Tran Date", "CHQNO", "Particulars"],
    "kotak":  ["Description", "Mode", "Withdrawals", "Deposits"],
    "pnb":    ["Narration", "Chq./Ref.No.", "Value Dt", "Withdrawal Amt.", "Deposit Amt."],
    "bob":    ["DATE", "PARTICULARS", "CHQ.NO.", "WITHDRAWALS", "DEPOSITS"],
    "canara": ["Date", "Particulars", "Chq No", "Debit", "Credit"],
    
}

BANK_TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank_templates")

def find_header_row(df: pd.DataFrame, signature: list) -> int:
    """Scan karo ki actual header row kahan hai — max 20 rows tak."""
    for i in range(min(20, len(df))):
        row_vals = set(str(v).strip() for v in df.iloc[i].values)
        if all(s in row_vals for s in signature):
            return i
    return -1

def detect_bank(df: pd.DataFrame) -> str | None:
    cols = set(df.columns.astype(str).str.strip())
    for bank, signature in BANK_SIGNATURES.items():
        if all(s in cols for s in signature):
            return bank
    # Column names mein nahi mila — rows mein dhundho
    for bank, signature in BANK_SIGNATURES.items():
        if find_header_row(df, signature) >= 0:
            return bank
    return None

def apply_bank_template(df: pd.DataFrame, bank: str) -> pd.DataFrame:
    template_path = os.path.join(BANK_TEMPLATES_DIR, f"{bank}.json")
    if not os.path.exists(template_path):
        return df

    with open(template_path) as f:
        config = json.load(f)

    # Auto-detect header row
    signature = BANK_SIGNATURES.get(bank, [])
    cols = set(df.columns.astype(str).str.strip())
    if signature and not all(s in cols for s in signature):
        header_row = find_header_row(df, signature)
        if header_row >= 0:
            new_cols = [str(v).strip() for v in df.iloc[header_row].values]
            # Duplicate columns handle karo
            seen = {}
            unique_cols = []
            for c in new_cols:
                if c in seen:
                    seen[c] += 1
                    unique_cols.append(f"{c}_{seen[c]}")
                else:
                    seen[c] = 0
                    unique_cols.append(c)
            df.columns = unique_cols
            df = df.iloc[header_row + 1:].reset_index(drop=True)

    # Header/footer rows skip
    skip_top = config.get("header_rows_to_skip", 0)
    skip_bottom = config.get("footer_rows_to_skip", 0)
    if skip_top > 0:
        df = df.iloc[skip_top:].reset_index(drop=True)
    if skip_bottom > 0:
        df = df.iloc[:-skip_bottom].reset_index(drop=True)

    # Column rename
    df = df.rename(columns={
        k.strip(): v for k, v in config["column_map"].items()
        if k.strip() in df.columns
    })

    # Amount clean
    for col in ["debit", "credit", "balance"]:
        if col in df.columns:
            for char in config.get("amount_remove_chars", []):
                df[col] = df[col].astype(str).str.replace(char, "", regex=False)
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    # Date standardize
    date_fmt = config.get("date_format")
    if "date" in df.columns and date_fmt:
        df["date"] = pd.to_datetime(
            df["date"], format=date_fmt, errors="coerce"
        ).dt.strftime("%Y-%m-%d")

    # Bank naam column add karo
    df["bank"] = config["bank_name"]

    return df


def parse_statement(path: str) -> pd.DataFrame:
    """Read a CSV or Excel statement, detect the bank and normalise it."""
    reader = pd.read_csv if path.lower().endswith(".csv") else pd.read_excel
    df = reader(path, dtype=str)
    bank = detect_bank(df)
    if bank is None:
        raise ValueError("Bank not recognised")
    return apply_bank_template(df, bank)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python parser.py <statement.csv|xlsx>")
    print(parse_statement(sys.argv[1]).to_string(index=False))
