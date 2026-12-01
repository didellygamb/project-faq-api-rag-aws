FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./backend
COPY frontend ./frontend
COPY .streamlit ./.streamlit
RUN mkdir -p /app/data/uploads

EXPOSE 8000 8501
