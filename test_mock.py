import sys
import logging

logging.basicConfig(level=logging.DEBUG)

def process_mock():
    # Mocking the dictionary returns from pymssql
    results = [{'FullName': 'Sedat Bayrakli', 'SSN': '27982596154', 'Login_Name': 'sedat', 'UserKey': 123}]
    
    sender = "905550000000"
    text = "27982596154"
    
    try:
        user_info = results[0]
        msg = f"👤 *{user_info['FullName']}* - Bilgiler size mi ait?\n\nLütfen *Evet* veya *Hayır* yazınız."
        print(msg)
    except Exception as e:
        print("Crash:", e)

if __name__ == "__main__":
    process_mock()
