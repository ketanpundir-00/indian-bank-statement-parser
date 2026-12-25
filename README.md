# Indian Bank Statement Parser

Detects the bank from a CSV/Excel statement and converts it to clean columns.
Early stage. Signatures: HDFC, SBI, ICICI, Axis, Kotak, PNB, Bank of Baroda, Canara.

## Usage

    pip install -r requirements.txt
    python parser.py statement.csv

Column mappings live in `bank_templates/<bank>.json`.

Never commit real bank statements. Use made-up sample data only.
