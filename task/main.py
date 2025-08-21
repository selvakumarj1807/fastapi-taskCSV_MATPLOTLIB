from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.responses import StreamingResponse
import pandas as pd
import matplotlib.pyplot as plt
from io import BytesIO

app = FastAPI(title="CSV Visualizer")

# In-memory storage
store = {"data": None, "time_column": None}


@app.post("/upload")
async def upload_csv(file: UploadFile = File(...)):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are allowed.")

    try:
        df = pd.read_csv(file.file)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read CSV: {e}")

    if df.empty:
        raise HTTPException(status_code=400, detail="CSV is empty.")

    # Detect numeric and datetime columns
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    date_cols = df.select_dtypes(include=["datetime", "datetimetz"]).columns.tolist()

    if not date_cols:
        # Try to auto-convert first column to datetime
        for col in df.columns:
            try:
                df[col] = pd.to_datetime(df[col])
                date_cols.append(col)
                break
            except Exception:
                continue

    if len(numeric_cols) < 2:
        raise HTTPException(status_code=400, detail="CSV must have at least 2 numeric columns.")
    if not date_cols:
        raise HTTPException(status_code=400, detail="CSV must have at least 1 datetime column.")

    store["data"] = df
    store["time_column"] = date_cols[0]

    return {
        "message": "CSV uploaded successfully",
        "numeric_columns": numeric_cols,
        "time_column": date_cols[0],
    }


@app.get("/visualizations/line")
async def line_plot(numeric_col: str = Query(..., description="Numeric column to plot over time")):
    df = store.get("data")
    time_col = store.get("time_column")

    if df is None:
        raise HTTPException(status_code=400, detail="No CSV uploaded yet.")
    if numeric_col not in df.columns:
        raise HTTPException(status_code=400, detail=f"Column '{numeric_col}' not found.")
    if not pd.api.types.is_numeric_dtype(df[numeric_col]):
        raise HTTPException(status_code=400, detail=f"Column '{numeric_col}' is not numeric.")

    # Create line plot
    fig, ax = plt.subplots()
    ax.plot(df[time_col], df[numeric_col], marker="o")
    ax.set_title(f"{numeric_col} over Time")
    ax.set_xlabel(time_col)
    ax.set_ylabel(numeric_col)
    plt.xticks(rotation=45)

    buf = BytesIO()
    plt.tight_layout()
    plt.savefig(buf, format="png")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


@app.get("/visualizations/histogram")
async def hist_plot(numeric_col: str = Query(..., description="Numeric column for histogram")):
    df = store.get("data")

    if df is None:
        raise HTTPException(status_code=400, detail="No CSV uploaded yet.")
    if numeric_col not in df.columns:
        raise HTTPException(status_code=400, detail=f"Column '{numeric_col}' not found.")
    if not pd.api.types.is_numeric_dtype(df[numeric_col]):
        raise HTTPException(status_code=400, detail=f"Column '{numeric_col}' is not numeric.")

    # Create histogram
    fig, ax = plt.subplots()
    df[numeric_col].hist(ax=ax, bins=20)
    ax.set_title(f"Histogram of {numeric_col}")
    ax.set_xlabel(numeric_col)
    ax.set_ylabel("Frequency")

    buf = BytesIO()
    plt.tight_layout()
    plt.savefig(buf, format="png")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")
