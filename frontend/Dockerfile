FROM python:3.10-slim

WORKDIR /app

# Install streamlit and requests directly to be safe
RUN pip install --no-cache-dir streamlit requests

# Copy frontend code
COPY . .

EXPOSE 8501

# Run Streamlit
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]