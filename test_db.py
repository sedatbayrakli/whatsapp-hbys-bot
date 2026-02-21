import sys
from config import settings
from core.database import db

query = """
    DECLARE @StartDate datetime = CAST(GETDATE() AS DATE);
    DECLARE @EndDate datetime = DATEADD(ms, -3, DATEADD(day, 1, @StartDate));

    DECLARE @Total money;
    SELECT @Total = SUM((ISNULL(SD.Cash_Total,0) + ISNULL(SD.CC_Total,0) + ISNULL(SD.CQ_Total,0) + ISNULL(SD.PN_Total,0) + ISNULL(SD.EXC_Total,0) + ISNULL(SD.RND_Total,0) + ISNULL(SD.MoneyTransfer_Total,0)) - ISNULL(SD.RET_Total,0))
    FROM T_SafeDeposit SD WITH (NOLOCK)
    WHERE SD.Keyfield > 0 AND SD.Date_ >= @StartDate AND SD.Date_ <= @EndDate;

    SELECT 
        '📢 *GÜNLÜK KASA RAPORU*' + CHAR(13) + CHAR(10) +
        '----------------------------------' + CHAR(13) + CHAR(10) +
        '💵 Nakit: ' + REPLACE(REPLACE(REPLACE(CONVERT(varchar, CAST(SUM(SD.Cash_Total) AS money), 1), ',', '*'), '.', ','), '*', '.') + 
        ' ( %' + CAST(CAST(SUM(SD.Cash_Total) * 100 / NULLIF(@Total, 0) AS int) AS varchar) + ')' + CHAR(13) + CHAR(10) +
        
        '💳 K.Kartı: ' + REPLACE(REPLACE(REPLACE(CONVERT(varchar, CAST(SUM(SD.CC_Total) AS money), 1), ',', '*'), '.', ','), '*', '.') + 
        ' ( %' + CAST(CAST(SUM(SD.CC_Total) * 100 / NULLIF(@Total, 0) AS int) AS varchar) + ')' + CHAR(13) + CHAR(10) +
        
        '🔄 Diğer: ' + REPLACE(REPLACE(REPLACE(CONVERT(varchar, CAST(SUM(ISNULL(SD.CQ_Total, 0) + ISNULL(SD.PN_Total, 0) + ISNULL(SD.MoneyTransfer_Total, 0) + ISNULL(SD.EXC_Total, 0)) AS money), 1), ',', '*'), '.', ','), '*', '.') + 
        ' ( %' + CAST(CAST(SUM(ISNULL(SD.CQ_Total, 0) + ISNULL(SD.PN_Total, 0) + ISNULL(SD.MoneyTransfer_Total, 0) + ISNULL(SD.EXC_Total, 0)) * 100 / NULLIF(@Total, 0) AS int) AS varchar) + ')' + CHAR(13) + CHAR(10) +
        
        '❌ İade: ' + REPLACE(REPLACE(REPLACE(CONVERT(varchar, CAST(SUM(SD.RET_Total) AS money), 1), ',', '*'), '.', ','), '*', '.') + CHAR(13) + CHAR(10) +
        '----------------------------------' + CHAR(13) + CHAR(10) +
        '💰 *NET TOPLAM: ' + REPLACE(REPLACE(REPLACE(CONVERT(varchar, CAST(@Total AS money), 1), ',', '*'), '.', ','), '*', '.') + '*' + CHAR(13) + CHAR(10) +
        '📊 İşlem Sayısı: ' + CAST(COUNT(SD.Keyfield) AS varchar) AS "__RAW__Rapor"
    FROM T_SafeDeposit SD WITH (NOLOCK)
    WHERE SD.Keyfield > 0
    AND SD.Date_ >= @StartDate AND SD.Date_ <= @EndDate
"""

results = db.execute_query(query)
print("RESULTS:", repr(results))
