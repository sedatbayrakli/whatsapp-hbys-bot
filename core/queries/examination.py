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
        N'✅ Geldi: *' + CAST(SUM(CASE WHEN APT.Status = 2 THEN 1 ELSE 0 END) AS varchar) +
        N'*  |  📋 Toplam: *' + CAST(COUNT(APT.Keyfield) AS varchar) + N'*' + CHAR(13) + CHAR(10) +
        N'----------------------------------' + CHAR(13) + CHAR(10) +
        ISNULL(STUFF((
            SELECT CHAR(13) + CHAR(10) +
            CONVERT(varchar(5), S_APT.Start_Date, 108) + N' ' +
            CASE S_APT.Status
                WHEN 2 THEN N'✅'
                WHEN 1 THEN N'⏳'
                WHEN 0 THEN N'📋'
                ELSE N'❓'
            END + N' ' +
            ISNULL(S_PM.Name + N' ' + S_PM.Surname, N'Bilinmiyor')
            FROM T_AppointmentsTra S_APT WITH (NOLOCK)
            LEFT JOIN T_PatientCase S_PC WITH (NOLOCK) ON S_PC.PTN = S_APT.Patient_Key
            LEFT JOIN T_PatientMast S_PM WITH (NOLOCK) ON S_PM.Keyfield = S_PC.Patient_Key
            WHERE S_APT.Resource_Key = @rkey
              AND S_APT.Start_Date >= @dt1
              AND S_APT.Start_Date < DATEADD(day, 1, @dt2)
              AND S_APT.Type IN (0,1,2,3,4)
            ORDER BY S_APT.Start_Date
            FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), 1, 2, ''), N'')
    AS [__RAW__RandevularimListesi]
    FROM T_AppointmentsTra APT WITH (NOLOCK)
    WHERE APT.Resource_Key = @rkey
      AND APT.Start_Date >= @dt1
      AND APT.Start_Date < DATEADD(day, 1, @dt2)
      AND APT.Type IN (0,1,2,3,4)
"""

EXAMINATION_QUERIES = {
    # Examination Count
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
                    Where PC.Open_Date>=@dtStart And Pc.Open_Date<DATEADD(day, 1, @dtEnd)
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
    
    # Patient Count Today
    "patient_count": {
        "keywords": ["!hasta", "!hastasayisi", "!patient"],
        "description": "Günlük hasta sayisi",
        "query": """
            SELECT 
                COUNT(*) as HASTA_SAYISI,
                COUNT(DISTINCT BIRIM) as BIRIM_SAYISI
            FROM HASTA_KABUL
            WHERE TARIH >= '{START_DATE}' AND TARIH < DATEADD(day, 1, '{END_DATE}')
        """,
        "procedure": None,
        "format": "patient_count"
    },
    
    # Appointment Report
    "appointments": {
        "keywords": ["!randevu", "!randevular", "!appointment"],
        "description": "Günlük randevu raporu (geldi/toplam branş bazlı)",
        "query": """
            DECLARE @dt1 datetime = '{START_DATE}';
            DECLARE @dt2 datetime = '{END_DATE}';

            DECLARE @Header NVARCHAR(MAX);
            IF CAST(@dt1 AS DATE) = CAST(@dt2 AS DATE)
                SET @Header = N'📅 *RANDEVU RAPORU (' + CONVERT(varchar, CAST(@dt1 AS DATE), 104) + N')*';
            ELSE
                SET @Header = N'📅 *RANDEVU RAPORU (' + CONVERT(varchar, CAST(@dt1 AS DATE), 104) + N' - ' + CONVERT(varchar, CAST(@dt2 AS DATE), 104) + N')*';

            ;WITH BransOzet AS (
                SELECT 
                    ISNULL(BM.Description, N'Tanımsız Branş') AS Brans,
                    COUNT(APT.Keyfield) AS Toplam,
                    SUM(CASE WHEN APT.Status = 2 THEN 1 ELSE 0 END) AS Geldi
                FROM T_AppointmentsTra APT WITH (NOLOCK)
                LEFT JOIN T_AppointmentTypeMast APTM WITH (NOLOCK) ON APTM.Keyfield = APT.Appointment_Type_Key
                LEFT JOIN T_ResourceMast RM WITH (NOLOCK) ON RM.Keyfield = APT.Resource_Key
                LEFT JOIN T_PersonMast PcPm WITH (NOLOCK) ON PcPm.Resource_Key = RM.Keyfield
                LEFT JOIN T_BranchMast BM WITH (NOLOCK) ON BM.Keyfield = PcPm.Branch_Key
                WHERE APT.Start_Date >= @dt1 AND APT.Start_Date < DATEADD(day, 1, @dt2)
                AND APT.Type IN (0,1,2,3,4)
                AND APTM.Appointment_Type IN (0, 2, 3)
                AND APT.Resource_Key IN (22,24,25,26,29,30,31,32,33,35,36,38,39,41,42,43,44,45,46,47,48,49,50,52,53,55,57,59,60,61,62,63,64,66,67,68,69,70,71,72,75,77,79,80,82,83,84,85,86,87,88,89,90,91,92,93,94,95,96,97,98,99,100,102,104,106,108,109,110,111,114,115,116,117,118,119,120,121,122,123,124,125,126,127,128,129,130,131,132,133,134,135,136,137,138,139,140,141,142,143,144,145,146,147,148,149,150,151,152,153,154,155,156,157,158,159,160,161,162,163,164,165,166,167,168,169,170,171,172,173,174,175,176,177,178,179,180,181,182,183,184,185,186,187,188,189,190,191,192,193,194,195,196,197,198,199,200,201,202,203,204,205,206,207,208,209,210,211,212,213,214,215,216,217,218,219,220,221,222,223,224,225,226,227,228,229,230,231,232,233,234,235,236,237,238,239,240,241,242,243,244,245,246,247,248,249,250,251,252,253,254,255,256,257,258,259,260,261,262,263,264,265,266,267,268,269,270,271,272,273,274,275,276,277,278,279,280,281,282,283,284,285,286,287,288,289,290,291,292,293,294,295,296,297,298,299,300,301,302,303,304,305,306,307,308,309,310,311,312,313,314,315,316,317,318,319,320,321,322,323,324,325,326,328,329,330,331,332,333,334,335,336,337,338,339,340,341,342,343,344,345,346,347,348,349,350,351,352,353,354,355,356,357,358,359,360,361,362,363,364,365,366,367,368,369,370,371,372,373,374,375,376,377,378,379,380,381,382,383,384,385,386,387,388,389,390,391,392,393,394,395,396,397,398,399,400,401,402,403,404,405,406,407,408,409,410,411,412,413,414,415,416,417,418,419,420,421,422,423,424,425,426,427,428,429,430,431,432,433,434,435,436,437,438,439,440,441,442,443,444,445,446,447,448,449,450,451,452,453,454,455,456,457,458,459,460,461,462,463,464,465,466,467,468,469,470,471,472,473,474,475,476,477,478,479,480,481,482,483,484,485,486,487,488,489,490,491,492,493,494,495,496,497,498,499,500)
                GROUP BY BM.Description
            )
            SELECT 
                @Header + CHAR(13) + CHAR(10) +
                N'----------------------------------' + CHAR(13) + CHAR(10) +
                N'✅ Geldi: *' + CAST(SUM(Geldi) AS varchar) + N'*  |  📋 Toplam: *' + CAST(SUM(Toplam) AS varchar) + N'*' + CHAR(13) + CHAR(10) +
                N'----------------------------------' + CHAR(13) + CHAR(10) +
                N'🏥 *BRANŞ DETAYLARI*' + CHAR(13) + CHAR(10) +
                ISNULL(STUFF((
                    SELECT CHAR(13) + CHAR(10) + N'• ' + Brans + N': ' + CAST(Geldi AS varchar) + N'/' + CAST(Toplam AS varchar)
                    FROM BransOzet
                    ORDER BY Toplam DESC
                    FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), 1, 2, ''), N'')
            AS [__RAW__Randevu]
            FROM BransOzet
        """,
        "procedure": None,
        "format": "appointments"
    },


    # Doctor Performance
    "doctor_stats": {
        "keywords": ["!doktor", "!doktoristatistik", "!doctor"],
        "description": "Doktor performans istatistikleri",
        "query": """
            SELECT TOP 10
                DOKTOR_ADI,
                HASTA_SAYISI,
                TOPLAM_TUTAR
            FROM RAPOR_DOKTOR_PERFORMANS
            WHERE TARIH >= '{START_DATE}' AND TARIH < DATEADD(day, 1, '{END_DATE}')
            ORDER BY HASTA_SAYISI DESC
        """,
        "procedure": None,
        "format": "doctor_stats"
    },

    # Pending Lab Results
    "lab_pending": {
        "keywords": ["!lab", "!laboratuvar", "!labpending"],
        "description": "Bekleyen laboratuvar istekleri",
        "query": """
            SELECT TOP 15
                BARKOD,
                HASTA_ADI,
                TEST_ADI,
                ISTEK_TARIHI
            FROM LAB_ISTEK
            WHERE DURUM = 'BEKLIYOR'
            ORDER BY ISTEK_TARIHI DESC
        """,
        "procedure": None,
        "format": "lab_pending"
    },

    # Bed Status
    "bed_status": {
        "keywords": ["!yatak", "!yatakdurumu", "!bed"],
        "description": "Yatak doluluk durumu",
        "query": """
            SELECT 
                SERVIS,
                TOPLAM_YATAK,
                DOLU_YATAK,
                BOS_YATAK,
                DOLULUK_ORANI
            FROM YATAK_DURUM
            ORDER BY DOLULUK_ORANI DESC
        """,
        "procedure": None,
        "format": "bed_status"
    }
}
