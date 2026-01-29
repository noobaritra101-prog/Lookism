# 1. Use a lightweight Python version
FROM python:3.10-slim

# 2. Set the folder inside the container
WORKDIR /app

# 3. Copy the requirements file to the container
COPY requirements.txt .

# 4. Install the required libraries (Telethon, etc.)
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy all your bot files (main.py, database.py, etc.) into the container
COPY . .

# 6. Command to start the bot
CMD ["python", "main.py"]
