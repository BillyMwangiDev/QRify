@echo off
echo Creating virtual environment...
python -m venv venv
if errorlevel 1 (
    echo Failed to create venv. Trying with full path...
    "C:\Program Files\Python314\python.exe" -m venv venv
)

echo Activating venv...
call venv\Scripts\activate

echo Installing dependencies...
pip install -r requirements.txt

echo Running migrations...
python manage.py makemigrations core events
python manage.py migrate

echo Setup complete! Run 'venv\Scripts\python manage.py runserver' to start.
pause
