import sys
import os
from datetime import datetime, timedelta

# Add current dir to path
sys.path.append(os.getcwd())

from core.database import db
from core.queries.revenue import REVENUE_QUERIES

def test_ciro(date_param=None):
    query_config = REVENUE_QUERIES["daily_revenue"]
    query = query_config["query"]
    
    start_date = datetime.now()
    end_date = datetime.now()
    
    if date_param == "dun":
        start_date = end_date = datetime.now() - timedelta(days=1)
    
    query = query.replace("{START_DATE}", start_date.strftime("%Y-%m-%d 00:00:00"))
    query = query.replace("{END_DATE}", end_date.strftime("%Y-%m-%d 23:59:59"))
    
    print(f"--- Testing !ciro {'dün' if date_param else 'bugün'} ---")
    print(f"Dates: {start_date.date()} to {end_date.date()}")
    
    try:
        results = db.execute_query(query)
        if not results:
            print("Result: EMPTY")
        else:
            for row in results:
                print(f"Result: {row.get('__RAW__Rapor', 'No __RAW__Rapor column')}")
    except Exception as e:
        print(f"Error: {e}")
    print("-" * 40)

if __name__ == "__main__":
    test_ciro()
    test_ciro("dun")
