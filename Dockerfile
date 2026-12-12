FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gspread
COPY . .
# server par: cron / scheduler se "python run.py run" chalao
CMD ["python", "run.py", "run"]
