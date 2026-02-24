REVENUE_QUERIES = {
    # Daily Revenue Query
    "daily_revenue": {
        "keywords": ["!ciro", "!gunlukciro", "!gunluk_ciro", "!revenue"],
        "description": "Günlük ciro bilgisi",
        "query": """
            DECLARE @StartDate datetime = CAST('{START_DATE}' AS DATE);
            DECLARE @EndDate datetime = CAST('{END_DATE}' AS DATE);

            DECLARE @Total money;
            SELECT @Total = ISNULL(SUM((ISNULL(SD.Cash_Total,0) + ISNULL(SD.CC_Total,0) + ISNULL(SD.CQ_Total,0) + ISNULL(SD.PN_Total,0) + ISNULL(SD.EXC_Total,0) + ISNULL(SD.RND_Total,0) + ISNULL(SD.MoneyTransfer_Total,0)) - ISNULL(SD.RET_Total,0)), 0)
            FROM T_SafeDeposit SD WITH (NOLOCK)
            WHERE SD.Keyfield > 0 AND SD.Date_ >= @StartDate AND SD.Date_ < DATEADD(day, 1, @EndDate);
            
            DECLARE @Header NVARCHAR(MAX);
            IF @StartDate = @EndDate
                SET @Header = N'📢 *GÜNLÜK KASA RAPORU (' + CONVERT(varchar, @StartDate, 104) + N')*';
            ELSE
                SET @Header = N'📢 *KASA RAPORU (' + CONVERT(varchar, @StartDate, 104) + N' - ' + CONVERT(varchar, @EndDate, 104) + N')*';

            SELECT 
                @Header + CHAR(13) + CHAR(10) +
                N'----------------------------------' + CHAR(13) + CHAR(10) +
                N'💵 Nakit: ' + REPLACE(REPLACE(REPLACE(CONVERT(varchar, CAST(ISNULL(SUM(SD.Cash_Total), 0) AS money), 1), ',', '*'), '.', ','), '*', '.') + 
                N' ( %' + CAST(CAST(ISNULL(SUM(SD.Cash_Total), 0) * 100 / NULLIF(@Total, 0) AS int) AS varchar) + N')' + CHAR(13) + CHAR(10) +
                
                N'💳 K.Kartı: ' + REPLACE(REPLACE(REPLACE(CONVERT(varchar, CAST(ISNULL(SUM(SD.CC_Total), 0) AS money), 1), ',', '*'), '.', ','), '*', '.') + 
                N' ( %' + CAST(CAST(ISNULL(SUM(SD.CC_Total), 0) * 100 / NULLIF(@Total, 0) AS int) AS varchar) + N')' + CHAR(13) + CHAR(10) +
                
                N'🔄 Diğer: ' + REPLACE(REPLACE(REPLACE(CONVERT(varchar, CAST(ISNULL(SUM(ISNULL(SD.CQ_Total, 0) + ISNULL(SD.PN_Total, 0) + ISNULL(SD.MoneyTransfer_Total, 0) + ISNULL(SD.EXC_Total, 0)), 0) AS money), 1), ',', '*'), '.', ','), '*', '.') + 
                N' ( %' + CAST(CAST(ISNULL(SUM(ISNULL(SD.CQ_Total, 0) + ISNULL(SD.PN_Total, 0) + ISNULL(SD.MoneyTransfer_Total, 0) + ISNULL(SD.EXC_Total, 0)), 0) * 100 / NULLIF(@Total, 0) AS int) AS varchar) + N')' + CHAR(13) + CHAR(10) +
                
                N'❌ İade: ' + REPLACE(REPLACE(REPLACE(CONVERT(varchar, CAST(ISNULL(SUM(SD.RET_Total), 0) AS money), 1), ',', '*'), '.', ','), '*', '.') + CHAR(13) + CHAR(10) +
                N'----------------------------------' + CHAR(13) + CHAR(10) +
                N'💰 *NET TOPLAM: ' + REPLACE(REPLACE(REPLACE(CONVERT(varchar, CAST(ISNULL(@Total, 0) AS money), 1), ',', '*'), '.', ','), '*', '.') + N'*' + CHAR(13) + CHAR(10) +
                N'📊 İşlem Sayısı: ' + CAST(ISNULL(COUNT(SD.Keyfield), 0) AS varchar) AS "__RAW__Rapor"
            FROM T_SafeDeposit SD WITH (NOLOCK)
            WHERE SD.Keyfield > 0
            AND SD.Date_ >= @StartDate AND SD.Date_ < DATEADD(day, 1, @EndDate)
        """,
        "procedure": None,
        "format": "daily_revenue"
    },
    
    # Monthly Revenue Query
    "monthly_revenue": {
        "keywords": ["!aylikciro", "!aylik_ciro", "!monthly"],
        "description": "Aylik ciro özeti",
        "query": """
            SELECT 
                YIL,
                AY,
                TOPLAM_CIRO,
                HASTA_SAYISI
            FROM RAPOR_AYLIK_CIRO
            WHERE YIL = YEAR(GETDATE())
            AND AY = MONTH(GETDATE())
        """,
        "procedure": None,
        "format": "monthly_revenue"
    },

    # Collection Summary
    "collection": {
        "keywords": ["!tahsilat", "!collection"],
        "description": "Günlük tahsilat özeti",
        "query": """
            SELECT 
                TOPLAM_TAHSILAT,
                NAKIT,
                KREDI_KARTI,
                HASTA_SAYISI
            FROM RAPOR_GUNLUK_TAHSILAT
            WHERE TARIH >= '{START_DATE}' AND TARIH < DATEADD(day, 1, '{END_DATE}')
        """,
        "procedure": None,
        "format": "collection"
    },

    # Earnings Breakdown (Hakediş)
    "earnings_breakdown": {
        "keywords": ["!kurum", "!kurum_hakedis", "!hakedis", "!earnings"],
        "description": "Kurum Grubuna Göre Tahakkuk ve Tahsilat Hakediş Özeti",
        "query": """
            /* Parametrelerin Tanımlanması */
            DECLARE @dt1 datetime = '{START_DATE}';
            DECLARE @dt2 datetime = '{END_DATE}';
            DECLARE @PerInv bit = 1;
            DECLARE @addPriceKey bigint = 0; -- Hariç tutulacak hizmet anahtarı
            DECLARE @queryType bit = 0; -- 0: Tahakkuk, 1: Tahsilat
            DECLARE @Vat_Type bit = 1; -- 1: KDV Dahil

            /* 1. Aşama: Verilerin Geçici Tabloya Toplanması */
            IF OBJECT_ID('tempdb..#InsCompTile') IS NOT NULL DROP TABLE #InsCompTile;

            SELECT 
                PC.Patient_Code,
                PC.PTN, 
                TreatDesc = PC.Treatment_Kind, 
                InsCompKey = PCI.Ins_Comp_Key, 
                AppType = PCTra.Appointment_Type, 
                MedicType = MM.Type_, 
                PatientTotal = Round(Isnull(Sum(Case When Isnull(PCTra.Is_Cancel,0) <> 0 Then 0 When Isnull(PCI.Type_,0) = 0 Then PCTra.Patient_Unit_Price*Pctra.Quantity + Case When @Vat_Type <> 1 Then 0 Else PCtra.Patient_Vat End End),0),2),
                PatientSDTotal = Round(Isnull(Sum(Case When Isnull(PCI.Type_,0) = 0 Then Case When PCTra.SD_Key Is Not Null Then PCTra.Patient_Unit_Price*Pctra.Quantity + Case When @Vat_Type <> 1 Then 0 Else PCtra.Patient_Vat End Else ISNULL(PCtra.Patient_Advance_Price,0) End End),0),2),
                InsTotal = Round(Isnull(Sum(Case When Pctra.Is_Cancel = 1 Then 0 When PCTRAI.Per_Inv <> @PerInv Then 0 Else PCTRAI.Ins_Unit_Price*Pctra.Quantity + Case When @Vat_Type <> 1 Then 0 Else PCTRAI.Ins_Vat End End),0),2),
                InsInvTotal = Round(ISNULL(Sum(Case When ISNULL(PCTraI.Ins_Inv_Key,PCTraI.IsMedulaInvoiced) Is Null Then 0 Else PCTRAI.Ins_Unit_Price*Pctra.Quantity + Case When @Vat_Type <> 1 Then 0 Else PCTRAI.Ins_Vat End End),0),2),
                PatCreatedDate = PM.Insert_Date 
            INTO #InsCompTile 
            FROM T_PatientCaseTraIns PCTRAI with (Nolock) 
            JOIN T_PatientCaseIns PCI with (Nolock) on PCI.PTN=PCTRAI.PTN And PCI.Ins_Comp_Key=PCTRAI.Ins_Comp_Key 
            JOIN T_PatientCaseTra PCTra with (Nolock) on PCTra.Keyfield=PCTRAI.Master_Key 
            JOIN T_PatientCase PC With (Nolock) on PC.PTN=PCI.PTN 
            JOIN T_PatientMast PM With (Nolock) on PM.Code = PC.Patient_Code 
            JOIN T_MedicMast MM With (Nolock) on MM.Keyfield=PCTra.Medic_Key 
            WHERE PCTra.Medication_Date >= @dt1 And PCTra.Medication_Date < DATEADD(day, 1, @dt2) And Pctra.Medic_Key <> @addPriceKey 
            GROUP BY PC.Patient_Code, PC.PTN, PCI.Ins_Comp_Key, PCTra.Appointment_Type, MM.Type_, PC.Treatment_Kind, PM.Insert_Date;

            /* 2. Aşama: WhatsApp Formatında Tek Satır Metin Oluşturma */
            SELECT 
                N'🏥 *' + CAST(ICM.Description AS NVARCHAR(MAX)) + N'* ' + CHAR(10) +
                N'📅 _' + CONVERT(NVARCHAR, @dt1, 104) + N' - ' + CONVERT(NVARCHAR, @dt2, 104) + N'_' + CHAR(10) +
                N'------------------------------------------' + CHAR(10) +
                N'👥 *Hasta:* ' + CAST(Count(Distinct Patient_Code) AS NVARCHAR(MAX)) + N' (✨Yeni: ' + CAST(Count(Distinct Case When PatCreatedDate >= @dt1 Then Patient_Code Else Null End) AS NVARCHAR(MAX)) + N')' + CHAR(10) +
                N'📑 *İşlem:* ' + CAST(Count(Distinct PTN) AS NVARCHAR(MAX)) + CHAR(10) +
                N'🔪 *Ameliyat:* ' + CAST(Sum(Case When AppType=2 then 1 else 0 end) AS NVARCHAR(MAX)) + CHAR(10) +
                N'------------------------------------------' + CHAR(10) +
                N'💰 *GELİR DAĞILIMI*' + CHAR(10) +
                N'🩺 Muayene: ' + CAST(FORMAT(Isnull(Sum(Case When AppType=0 then Case When @queryType=0 then PatientTotal+InsTotal Else PatientSDTotal+InsInvTotal End Else 0 End ) ,0), 'N2') AS NVARCHAR(MAX)) + N' TL' + CHAR(10) +
                N'🧪 Laboratuvar: ' + CAST(FORMAT(Isnull( Sum( Case When MedicType=4 then Case When @queryType=0 then PatientTotal+InsTotal Else PatientSDTotal+InsInvTotal End Else 0 End ) ,0), 'N2') AS NVARCHAR(MAX)) + N' TL' + CHAR(10) +
                N'☢️ Radyoloji: ' + CAST(FORMAT(Isnull( Sum( Case When MedicType=3 then Case When @queryType=0 then PatientTotal+InsTotal Else PatientSDTotal+InsInvTotal End Else 0 End ) ,0), 'N2') AS NVARCHAR(MAX)) + N' TL' + CHAR(10) +
                N'📦 Stok/İlaç: ' + CAST(FORMAT(Isnull( Sum( Case When MedicType in (5,6,7) then Case When @queryType=0 then PatientTotal+InsTotal Else PatientSDTotal+InsInvTotal End Else 0 End ) ,0), 'N2') AS NVARCHAR(MAX)) + N' TL' + CHAR(10) +
                N'🏥 Yatış: ' + CAST(FORMAT(Isnull( Sum( Case When TreatDesc='Y' then Case When @queryType=0 then PatientTotal+InsTotal Else PatientSDTotal+InsInvTotal End Else 0 End ) ,0), 'N2') AS NVARCHAR(MAX)) + N' TL' + CHAR(10) +
                N'------------------------------------------' + CHAR(10) +
                N'🚀 *TOPLAM KURUM TUTARI:* ' + CAST(FORMAT(Sum(Case When @queryType=0 then PatientTotal+InsTotal Else PatientSDTotal+InsInvTotal End), 'N2') AS NVARCHAR(MAX)) + N' TL'
            AS [__RAW__Hakedis]
            FROM #InsCompTile T
            JOIN T_InsCompMast ICM with (Nolock) on ICM.Keyfield = T.InsCompKey
            WHERE ICM.Insurance_Key = 2 -- Sadece istediğiniz grup
            GROUP BY ICM.Description;

            DROP TABLE #InsCompTile;
        """,
        "procedure": None,
        "format": "earnings_breakdown"
    }
}
