
from io import BytesIO
from typing import Tuple

import pandas as pd
import streamlit as st


REQUIRED_COLUMNS = [
    "注文日",
    "注文ID",
    "顧客名",
    "商品カテゴリ",
    "商品名",
    "担当者",
    "数量",
    "単価",
]


def load_file(uploaded_file) -> pd.DataFrame:
    """
    CSVまたはExcelファイルを読み込む。
    CSVはUTF-8-SIGを優先し、失敗した場合はCP932で読み込む。
    """
    file_name = uploaded_file.name.lower()

    if file_name.endswith(".csv"):
        try:
            uploaded_file.seek(0)
            return pd.read_csv(uploaded_file, encoding="utf-8-sig")
        except UnicodeDecodeError:
            uploaded_file.seek(0)
            return pd.read_csv(uploaded_file, encoding="cp932")

    if file_name.endswith((".xlsx", ".xls")):
        uploaded_file.seek(0)
        return pd.read_excel(uploaded_file)

    raise ValueError("CSVまたはExcelファイルをアップロードしてください。")


def validate_columns(df: pd.DataFrame) -> list[str]:
    """
    必須カラムが存在するかチェックする。
    """
    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    return missing_columns


def normalize_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    集計しやすいように型変換と売上金額の計算を行う。
    """
    normalized_df = df.copy()

    normalized_df["注文日"] = pd.to_datetime(
        normalized_df["注文日"],
        errors="coerce",
    )

    normalized_df["数量"] = pd.to_numeric(
        normalized_df["数量"],
        errors="coerce",
    )

    normalized_df["単価"] = pd.to_numeric(
        normalized_df["単価"],
        errors="coerce",
    )

    normalized_df["売上金額"] = normalized_df["数量"] * normalized_df["単価"]

    return normalized_df


def validate_rows(original_df: pd.DataFrame, normalized_df: pd.DataFrame) -> pd.DataFrame:
    """
    行単位の不備をチェックし、エラー一覧をDataFrameで返す。
    """
    errors = []

    for index, row in normalized_df.iterrows():
        row_no = index + 2  # CSV上の行番号。ヘッダー行を考慮して+2。

        if pd.isna(row["注文日"]):
            errors.append(
                {
                    "行番号": row_no,
                    "項目": "注文日",
                    "エラー内容": "日付として読み取れません",
                    "値": original_df.loc[index, "注文日"],
                }
            )

        if pd.isna(row["数量"]):
            errors.append(
                {
                    "行番号": row_no,
                    "項目": "数量",
                    "エラー内容": "数値として読み取れません",
                    "値": original_df.loc[index, "数量"],
                }
            )

        if pd.isna(row["単価"]):
            errors.append(
                {
                    "行番号": row_no,
                    "項目": "単価",
                    "エラー内容": "数値として読み取れません",
                    "値": original_df.loc[index, "単価"],
                }
            )

        for col in ["注文ID", "顧客名", "商品カテゴリ", "商品名", "担当者"]:
            if pd.isna(row[col]) or str(row[col]).strip() == "":
                errors.append(
                    {
                        "行番号": row_no,
                        "項目": col,
                        "エラー内容": "必須項目が空です",
                        "値": original_df.loc[index, col],
                    }
                )

    duplicated_order_ids = normalized_df[
        normalized_df["注文ID"].duplicated(keep=False)
    ]

    for index, row in duplicated_order_ids.iterrows():
        errors.append(
            {
                "行番号": index + 2,
                "項目": "注文ID",
                "エラー内容": "注文IDが重複しています",
                "値": row["注文ID"],
            }
        )

    return pd.DataFrame(errors)


def create_summary_tables(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    月別、担当者別、商品カテゴリ別の集計表を作成する。
    """
    valid_df = df.dropna(subset=["注文日", "数量", "単価", "売上金額"]).copy()

    valid_df["年月"] = valid_df["注文日"].dt.to_period("M").astype(str)

    monthly_sales = (
        valid_df.groupby("年月", as_index=False)
        .agg(
            売上金額=("売上金額", "sum"),
            注文件数=("注文ID", "count"),
            平均単価=("単価", "mean"),
        )
        .sort_values("年月")
    )

    staff_sales = (
        valid_df.groupby("担当者", as_index=False)
        .agg(
            売上金額=("売上金額", "sum"),
            注文件数=("注文ID", "count"),
        )
        .sort_values("売上金額", ascending=False)
    )

    category_sales = (
        valid_df.groupby("商品カテゴリ", as_index=False)
        .agg(
            売上金額=("売上金額", "sum"),
            注文件数=("注文ID", "count"),
        )
        .sort_values("売上金額", ascending=False)
    )

    return monthly_sales, staff_sales, category_sales


def create_excel_report(
    original_df: pd.DataFrame,
    normalized_df: pd.DataFrame,
    error_df: pd.DataFrame,
    monthly_sales: pd.DataFrame,
    staff_sales: pd.DataFrame,
    category_sales: pd.DataFrame,
) -> bytes:
    """
    集計結果をExcelファイルとして出力する。
    """
    output = BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        original_df.to_excel(writer, sheet_name="元データ", index=False)
        normalized_df.to_excel(writer, sheet_name="整形後データ", index=False)
        error_df.to_excel(writer, sheet_name="エラー一覧", index=False)
        monthly_sales.to_excel(writer, sheet_name="月別売上", index=False)
        staff_sales.to_excel(writer, sheet_name="担当者別売上", index=False)
        category_sales.to_excel(writer, sheet_name="カテゴリ別売上", index=False)

    return output.getvalue()


def main():
    st.set_page_config(
        page_title="売上レポート自動作成アプリ",
        layout="wide",
    )

    st.title("売上レポート自動作成アプリ")
    st.write(
        "CSVまたはExcelの売上データをアップロードすると、"
        "データチェック、集計、Excelレポート出力を自動で行います。"
    )

    st.sidebar.header("使い方")
    st.sidebar.write("1. CSVまたはExcelファイルをアップロード")
    st.sidebar.write("2. データチェック結果を確認")
    st.sidebar.write("3. 集計結果を確認")
    st.sidebar.write("4. Excelレポートをダウンロード")

    uploaded_file = st.file_uploader(
        "売上データをアップロードしてください",
        type=["csv", "xlsx", "xls"],
    )

    if uploaded_file is None:
        st.info("まずはCSVまたはExcelファイルをアップロードしてください。")
        return

    try:
        original_df = load_file(uploaded_file)
    except Exception as e:
        st.error(f"ファイルの読み込みに失敗しました: {e}")
        return

    st.subheader("アップロードデータ")
    st.dataframe(original_df, use_container_width=True)

    missing_columns = validate_columns(original_df)

    if missing_columns:
        st.error("必須カラムが不足しています。")
        st.write("不足カラム:", missing_columns)
        return

    normalized_df = normalize_data(original_df)
    error_df = validate_rows(original_df, normalized_df)

    st.subheader("データチェック結果")

    if error_df.empty:
        st.success("エラーは見つかりませんでした。")
    else:
        st.warning(f"{len(error_df)}件のエラーが見つかりました。")
        st.dataframe(error_df, use_container_width=True)

    monthly_sales, staff_sales, category_sales = create_summary_tables(normalized_df)

    total_sales = normalized_df["売上金額"].sum()
    total_orders = normalized_df["注文ID"].count()
    average_order_amount = total_sales / total_orders if total_orders > 0 else 0

    st.subheader("サマリー")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("売上合計", f"{total_sales:,.0f}円")

    with col2:
        st.metric("注文件数", f"{total_orders:,}件")

    with col3:
        st.metric("平均注文金額", f"{average_order_amount:,.0f}円")

    st.subheader("月別売上")
    st.dataframe(monthly_sales, use_container_width=True)
    st.bar_chart(monthly_sales.set_index("年月")["売上金額"])

    st.subheader("担当者別売上")
    st.dataframe(staff_sales, use_container_width=True)
    st.bar_chart(staff_sales.set_index("担当者")["売上金額"])

    st.subheader("商品カテゴリ別売上")
    st.dataframe(category_sales, use_container_width=True)
    st.bar_chart(category_sales.set_index("商品カテゴリ")["売上金額"])

    excel_data = create_excel_report(
        original_df=original_df,
        normalized_df=normalized_df,
        error_df=error_df,
        monthly_sales=monthly_sales,
        staff_sales=staff_sales,
        category_sales=category_sales,
    )

    st.subheader("Excelレポート出力")

    st.download_button(
        label="Excelレポートをダウンロード",
        data=excel_data,
        file_name="sales_report.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


if __name__ == "__main__":
    main()