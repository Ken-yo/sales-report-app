import pandas as pd

from app import normalize_data, create_summary_tables


def test_normalize_data_calculates_sales_amount():
    df = pd.DataFrame(
        {
            "注文日": ["2026-01-01"],
            "注文ID": ["ORD-001"],
            "顧客名": ["株式会社A"],
            "商品カテゴリ": ["PC"],
            "商品名": ["ノートPC"],
            "担当者": ["佐藤"],
            "数量": [2],
            "単価": [100000],
        }
    )

    result = normalize_data(df)

    assert result.loc[0, "売上金額"] == 200000


def test_create_summary_tables_returns_monthly_sales():
    df = pd.DataFrame(
        {
            "注文日": pd.to_datetime(["2026-01-01", "2026-01-15"]),
            "注文ID": ["ORD-001", "ORD-002"],
            "顧客名": ["株式会社A", "株式会社B"],
            "商品カテゴリ": ["PC", "PC"],
            "商品名": ["ノートPC", "デスクトップPC"],
            "担当者": ["佐藤", "田中"],
            "数量": [1, 2],
            "単価": [100000, 150000],
            "売上金額": [100000, 300000],
        }
    )

    monthly_sales, staff_sales, category_sales = create_summary_tables(df)

    assert monthly_sales.loc[0, "年月"] == "2026-01"
    assert monthly_sales.loc[0, "売上金額"] == 400000