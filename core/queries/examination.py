"""
Muayene ve Hasta Kabul ile ilgili SQL sorguları.
"""

PERSONAL_RANDEVU_QUERY = """
    DECLARE @dt1 datetime = '{START_DATE}';
    DECLARE @dt2 datetime = '{END_DATE}';
    DECLARE @rkey INT = {RESOURCE_KEY};

    DECLARE @Header NVARCHAR(MAX);
    IF CAST(@dt1 AS DATE) = CAST(@dt2 AS DATE)
        SET @Header = N'📅 *{DOCTOR_NAME} — RANDEVULARIM (' + CONVERT(varchar, CAST(@dt1 AS DATE), 104) + N')*';
    ELSE
        SET @Header = N'📅 *{DOCTOR_NAME} — RANDEVULARIM (' + CONVERT(varchar, CAST(@dt1 AS DATE), 104) + N' - ' + CONVERT(varchar, CAST(@dt2 AS DATE), 104) + N')*';

    SELECT 
        @Header + CHAR(13) + CHAR(10) +
        N'----------------------------------' + CHAR(13) + CHAR(10) +
        N'✅ Geldi: *' + CAST(ISNULL(SUM(CASE WHEN APT.Status = 1 THEN 1 ELSE 0 END), 0) AS varchar) +
        N'*  |  🚫 Gelmedi: *' + CAST(ISNULL(SUM(CASE WHEN APT.Status = 0 AND APT.Start_Date < GETDATE() THEN 1 ELSE 0 END), 0) AS varchar) +
        N'*  |  📋 Toplam: *' + CAST(ISNULL(COUNT(APT.Keyfield), 0) AS varchar) + N'*' + CHAR(13) + CHAR(10) +
        N'----------------------------------' + CHAR(13) + CHAR(10) +
        ISNULL(STUFF((
            SELECT CHAR(13) + CHAR(10) +
            CONVERT(varchar(5), S_APT.Start_Date, 108) + N' ' +
            CASE 
                WHEN S_APT.Status = 1 THEN N'✅'
                WHEN S_APT.Status = 2 THEN N'❌'
                WHEN S_APT.Status = 0 AND S_APT.Start_Date < GETDATE() THEN N'🚫'
                WHEN S_APT.Status = 0 THEN N'⏳'
                ELSE N'❓'
            END + N' ' +
            CAST(ISNULL(LTRIM(RTRIM(S_APT.Subject)), N'İsimsiz') AS NVARCHAR(MAX))
            FROM T_AppointmentsTra S_APT WITH (NOLOCK)
            WHERE S_APT.Resource_Key = @rkey
              AND S_APT.Start_Date >= @dt1
              AND S_APT.Start_Date < DATEADD(day, 1, CAST(@dt1 AS DATE))
              AND LEN(LTRIM(RTRIM(ISNULL(S_APT.Subject, '')))) > 2
            ORDER BY S_APT.Start_Date
            FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), 1, 2, ''), N'')
    AS [__RAW__RandevularimListesi]
    FROM T_AppointmentsTra APT WITH (NOLOCK)
    WHERE APT.Resource_Key = @rkey
      AND APT.Start_Date >= CAST(@dt1 AS DATE)
      AND APT.Start_Date < DATEADD(day, 1, CAST(@dt1 AS DATE))
      AND LEN(LTRIM(RTRIM(ISNULL(APT.Subject, '')))) > 2
"""

EXAMINATION_QUERIES = {
    # Muayene Sayıları Sorgusu
    "examination_count": {
        "keywords": ["!muayene", "!hasta_sayilari"],
        "description": "Bölüm bazlı hasta muayene sayıları",
        "query": """
            exec sp_executesql N'
            With CTE As (
                Select DeptDesc=B.Description,UnitDesc=U.Description,DocDesc=Per.Name+'' ''+Per.Surname,
                Patient_Class=Case Patient_Class When ''I'' Then N''Yatan'' When ''E'' Then N''Acil'' Else N''Ayaktan'' End,
                InsMDesc=Case When IM.Description Is Null Then N''ÖZEL HASTA'' Else IM.Description End,
                InsCDesc=Case When IC.Description Is Null Then N''ÖZEL HASTA'' Else IC.Description End,Adm_Count,
                Exam_Count=Case When IC.Description Is Null Then Exam Else Exam_Ins End,
                Mn=Case Mn When 1 Then N''01-Ocak'' When 2 Then N''02-Şubat'' When 3 Then N''03-Mart'' When 4 Then N''04-Nisan'' 
                When 5 Then N''05-Mayıs'' When 6 Then N''06-Haziran'' When 7 Then ''07-Temmuz'' When 8 Then N''08-Ağustos''
                When 9 Then N''09-Eylül'' When 10 Then N''10-Ekim'' When 11 Then N''11-Kasım'' When 12 Then N''12-Aralık'' End
                From (
                    Select PC.Unit_Key,PC.Doctor_Key,PC.Patient_Class,PCIns.Ins_Comp_Key,Adm_Count=Count(*),Mn=Month(PC.Open_Date),
                    Exam_Ins=(Select Count(*) From T_PatientCaseTraIns S_PCTraI With (NOLOCK) Join T_PatientCaseTra S_PCTra With (NOLOCK) On S_PCTra.Keyfield=S_PCTraI.Master_Key Join T_PatientCase S_PC With (NOLOCK) On S_PC.PTN=S_PCTra.PTN Left Join T_PatientCaseIns S_PCIns With (NOLOCK) On S_PCIns.PTN=S_PC.PTN And S_PCIns.Type_=0 Where S_PC.Open_Date>=@dtStart And S_PC.Open_Date<DATEADD(day, 1, @dtEnd) And Month(PC.Open_Date)=Month(S_PC.Open_Date) And S_PC.Unit_Key=PC.Unit_Key And S_PC.Doctor_Key=PC.Doctor_Key And S_PC.Patient_Class=PC.Patient_Class And S_PCIns.Ins_Comp_Key=PCIns.Ins_Comp_Key And S_PCTra.Appointment_Type=0),
                    Exam=(Select Count(*) From T_PatientCaseTra S_PCTra With (NOLOCK) Join T_PatientCase S_PC With (NOLOCK) On S_PC.PTN=S_PCTra.PTN Where S_PC.Open_Date>=@dtStart And S_PC.Open_Date<DATEADD(day, 1, @dtEnd) And Month(PC.Open_Date)=Month(S_PC.Open_Date) And S_PC.Unit_Key=PC.Unit_Key And S_PC.Doctor_Key=PC.Doctor_Key And S_PC.Patient_Class=PC.Patient_Class And S_PC.Patient_Type=0 And S_PCTra.Appointment_Type=0)
                    From T_PatientCase PC With (NOLOCK)
                    Left Join T_PatientCaseIns PCIns With (NOLOCK) On PCIns.PTN=PC.PTN And PCIns.Type_=0
                    Left Join T_MedulaTra MTra With (NOLOCK) On MTra.Prv_No=PCIns.Prv_No
                    Where PC.Open_Date >= CAST(@dtStart AS DATE) 
                      And PC.Open_Date < DATEADD(day, 1, CAST(@dtEnd AS DATE))
                    Group By PC.Unit_Key,PC.Doctor_Key,PC.Patient_Class,PCIns.Ins_Comp_Key,Month(PC.Open_Date)
            ) T
            Join T_UnitMast U On U.Keyfield=T.Unit_Key
            Join T_PersonMast Per On Per.Keyfield=T.Doctor_Key
            Left Join T_BranchMast B On B.Keyfield=U.Branch_Key
            Left Join T_InsCompMast IC On IC.Keyfield=T.Ins_Comp_Key
            Left Join T_InsMast IM On IM.Keyfield=IC.Insurance_Key
            ),
            GroupedDesc AS (
                Select 
                    DeptDesc, 
                    Patient_Class,
                    CASE WHEN InsMDesc LIKE N''%SOSYAL GÜVENLİK KURUMU%'' THEN N''SGK'' ELSE InsMDesc END AS InsMDesc,
                    SUM(ISNULL(Adm_Count, 0)) AS Total_Adm,
                    SUM(ISNULL(Exam_Count, 0)) AS Total_Exam
                From CTE
                Where ISNULL(Exam_Count, 0) > 0 OR ISNULL(Adm_Count, 0) > 0
                Group By DeptDesc, Patient_Class, CASE WHEN InsMDesc LIKE N''%SOSYAL GÜVENLİK KURUMU%'' THEN N''SGK'' ELSE InsMDesc END
            ),
            Summary AS (
                Select 
                    SUM(Total_Adm) as Grand_Adm, 
                    SUM(Total_Exam) as Grand_Exam,
                    SUM(CASE WHEN Patient_Class = N''Ayaktan'' THEN Total_Exam ELSE 0 END) as Sum_Ayaktan_Exam,
                    SUM(CASE WHEN Patient_Class = N''Yatan'' THEN Total_Exam ELSE 0 END) as Sum_Yatan_Exam,
                    SUM(CASE WHEN Patient_Class = N''Acil'' THEN Total_Exam ELSE 0 END) as Sum_Acil_Exam,
                    SUM(CASE WHEN Patient_Class = N''Ayaktan'' THEN Total_Adm ELSE 0 END) as Sum_Ayaktan_Adm,
                    SUM(CASE WHEN Patient_Class = N''Yatan'' THEN Total_Adm ELSE 0 END) as Sum_Yatan_Adm,
                    SUM(CASE WHEN Patient_Class = N''Acil'' THEN Total_Adm ELSE 0 END) as Sum_Acil_Adm
                From GroupedDesc
            )
            Select 
                N''🏥 *GENEL TOPLAM*'' + CHAR(13) + CHAR(10) +
                N''━━━━━━━━━━━━━━━━━━━'' + CHAR(13) + CHAR(10) +
                N''🩺 Başvuru: *'' + CAST((SELECT ISNULL(Grand_Adm, 0) FROM Summary) AS varchar) + N''* | Muayene: *'' + CAST((SELECT ISNULL(Grand_Exam, 0) FROM Summary) AS varchar) + N''*'' + CHAR(13) + CHAR(10) + CHAR(13) + CHAR(10) +
                
                N''🚶‍♂️ *Ayaktan:*   '' + CAST((SELECT ISNULL(Sum_Ayaktan_Adm, 0) FROM Summary) AS varchar) + N'' Başvuru / '' + CAST((SELECT ISNULL(Sum_Ayaktan_Exam, 0) FROM Summary) AS varchar) + N'' Muayene'' + CHAR(13) + CHAR(10) +
                N''🛏️ *Yatan:*     '' + CAST((SELECT ISNULL(Sum_Yatan_Adm, 0) FROM Summary) AS varchar) + N'' Başvuru / '' + CAST((SELECT ISNULL(Sum_Yatan_Exam, 0) FROM Summary) AS varchar) + N'' Muayene'' + CHAR(13) + CHAR(10) +
                N''🚑 *Acil:*       '' + CAST((SELECT ISNULL(Sum_Acil_Adm, 0) FROM Summary) AS varchar) + N'' Başvuru / '' + CAST((SELECT ISNULL(Sum_Acil_Exam, 0) FROM Summary) AS varchar) + N'' Muayene'' + CHAR(13) + CHAR(10) +
                
                N''[READ_MORE_TRICK]'' + CHAR(13) + CHAR(10) +
                
                N''📋 *BÖLÜM VE KURUM DETAYLARI*'' + CHAR(13) + CHAR(10) +
                N''━━━━━━━━━━━━━━━━━━━'' + CHAR(13) + CHAR(10) +
                (
                    Select 
                        CHAR(13) + CHAR(10) + N''🏷️ *'' + ISNULL(U.DeptDesc, N''Bilinmiyor'') + N''*'' + 
                        STUFF((
                            SELECT CHAR(13) + CHAR(10) + N''   👥 '' + ISNULL(G.Patient_Class, N'''') + N'' / '' + ISNULL(G.InsMDesc, N'''') + N'': *'' + CAST(G.Total_Adm AS varchar) + N''* Başvuru, *'' + CAST(G.Total_Exam AS varchar) + N''* Muayene''
                            FROM GroupedDesc G 
                            WHERE G.DeptDesc = U.DeptDesc 
                            ORDER BY G.Patient_Class, G.InsMDesc
                            FOR XML PATH(''''), TYPE).value(''.'', ''NVARCHAR(MAX)''), 1, 0, '''')
                    From (SELECT DISTINCT DeptDesc FROM GroupedDesc) U
                    Order By U.DeptDesc
                    FOR XML PATH(''''), TYPE).value(''.'', ''NVARCHAR(MAX)'') AS [__RAW__MuayeneListesi]
            ',N'@dtStart datetime,@dtEnd datetime',@dtStart='{START_DATE}',@dtEnd='{END_DATE}'
        """,
        "procedure": None,
        "format": "examination_count"
    },
    
    # Hasta Sayısı Sorgusu
    "patient_count": {
        "keywords": ["!hasta", "!hastasayisi", "!patient"],
        "description": "Günlük hasta sayisi",
        "query": """
            SELECT 
                COUNT(*) as HASTA_SAYISI,
                COUNT(DISTINCT Unit_Key) as BIRIM_SAYISI
            FROM T_PatientCase WITH (NOLOCK)
            WHERE Open_Date >= CAST('{START_DATE}' AS DATE) 
              AND Open_Date < DATEADD(day, 1, CAST('{END_DATE}' AS DATE))
        """,
        "procedure": None,
        "format": "patient_count"
    },
    
    # Randevu Raporu
    "appointments": {
        "keywords": ["!randevu", "!randevular", "!appointment"],
        "description": "Günlük randevu raporu (geldi/iptal/toplam branş bazlı)",
        "query": """
            DECLARE @dt1 datetime = '{START_DATE}';
            DECLARE @dt2 datetime = '{END_DATE}';

            DECLARE @Header NVARCHAR(MAX);
            IF CAST(@dt1 AS DATE) = CAST(@dt2 AS DATE)
                SET @Header = N'📅 *RANDEVU RAPORU (' + CONVERT(NVARCHAR, CAST(@dt1 AS DATE), 104) + N')*';
            ELSE
                SET @Header = N'📅 *RANDEVU RAPORU (' + CONVERT(NVARCHAR, CAST(@dt1 AS DATE), 104) + N' - ' + CONVERT(NVARCHAR, CAST(@dt2 AS DATE), 104) + N')*';

            ;WITH BaseData AS (
                SELECT 
                    APT.Keyfield,
                    APT.Status,
                    APT.Resource_Key
                FROM T_AppointmentsTra APT WITH (NOLOCK)
                WHERE APT.Start_Date >= CAST(@dt1 AS DATE) 
                  AND APT.Start_Date < DATEADD(day, 1, CAST(@dt2 AS DATE))
                  AND LEN(APT.Subject) > 2
            ),
            WithBranches AS (
                SELECT 
                    BD.*,
                    CAST(ISNULL(B.BransDesc, N'Tanımsız Branş') AS NVARCHAR(MAX)) AS Brans
                FROM BaseData BD
                OUTER APPLY (
                    SELECT TOP 1 BM.Description as BransDesc
                    FROM T_PersonMast PM WITH (NOLOCK)
                    JOIN T_BranchMast BM WITH (NOLOCK) ON BM.Keyfield = PM.Branch_Key
                    WHERE PM.Resource_Key = BD.Resource_Key
                    AND PM.Is_Active = 1
                    ORDER BY PM.Keyfield DESC
                ) B
            ),
            BransOzet AS (
                SELECT 
                    Brans,
                    COUNT(*) AS Toplam,
                    SUM(CASE WHEN Status = 1 THEN 1 ELSE 0 END) AS Geldi,
                    SUM(CASE WHEN Status = 2 THEN 1 ELSE 0 END) AS Iptal
                FROM WithBranches
                GROUP BY Brans
            )
            SELECT 
                @Header + CHAR(13) + CHAR(10) +
                N'----------------------------------' + CHAR(13) + CHAR(10) +
                N'✅ Geldi: *' + CAST(ISNULL(SUM(Geldi), 0) AS NVARCHAR(20)) + 
                N'* |  ❌ İptal: *' + CAST(ISNULL(SUM(Iptal), 0) AS NVARCHAR(20)) + 
                N'* |  📋 Toplam: *' + CAST(ISNULL(SUM(Toplam), 0) AS NVARCHAR(20)) + N'*' + CHAR(13) + CHAR(10) +
                N'----------------------------------' + CHAR(13) + CHAR(10) +
                N'🏥 *BRANŞ DETAYLARI*' + CHAR(13) + CHAR(10) +
                ISNULL(STUFF((
                    SELECT CHAR(13) + CHAR(10) + N'• ' + Brans + N': ' + 
                           CAST(Geldi AS NVARCHAR(20)) + N'G / ' + 
                           CAST(Iptal AS NVARCHAR(20)) + N'İ / ' + 
                           CAST(Toplam AS NVARCHAR(20)) + N'T'
                    FROM BransOzet
                    ORDER BY Toplam DESC
                    FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), 1, 2, ''), N'')
            AS [__RAW__Randevu]
            FROM BransOzet
        """,
        "procedure": None,
        "format": "appointments"
    }
}
