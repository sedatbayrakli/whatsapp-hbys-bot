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
                    Exam_Ins=(Select Count(*) From T_PatientCaseTra S_PCTra With (NOLOCK) Join T_PatientCase S_PC With (NOLOCK) On S_PC.PTN=S_PCTra.PTN Left Join T_PatientCaseIns S_PCIns With (NOLOCK) On S_PCIns.PTN=S_PC.PTN And S_PCIns.Type_=0 Where S_PC.Open_Date>=@dtStart And S_PC.Open_Date<=@dtEnd And Month(PC.Open_Date)=Month(S_PC.Open_Date) And S_PC.Unit_Key=PC.Unit_Key And S_PC.Doctor_Key=PC.Doctor_Key And S_PC.Patient_Class=PC.Patient_Class And S_PCIns.Ins_Comp_Key=PCIns.Ins_Comp_Key And S_PCTra.Appointment_Type=0),
                    Exam=(Select Count(*) From T_PatientCaseTra S_PCTra With (NOLOCK) Join T_PatientCase S_PC With (NOLOCK) On S_PC.PTN=S_PCTra.PTN Where S_PC.Open_Date>=@dtStart And S_PC.Open_Date<=@dtEnd And Month(PC.Open_Date)=Month(S_PC.Open_Date) And S_PC.Unit_Key=PC.Unit_Key And S_PC.Doctor_Key=PC.Doctor_Key And S_PC.Patient_Class=PC.Patient_Class And S_PC.Patient_Type=0 And S_PCTra.Appointment_Type=0)
                    From T_PatientCase PC With (NOLOCK)
                    Left Join T_PatientCaseIns PCIns With (NOLOCK) On PCIns.PTN=PC.PTN And PCIns.Type_=0
                    Left Join T_MedulaTra MTra With (NOLOCK) On MTra.Prv_No=PCIns.Prv_No
                    Where PC.Open_Date>=@dtStart And Pc.Open_Date<=@dtEnd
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
            WHERE TARIH = CAST(GETDATE() AS DATE)
        """,
        "procedure": None,
        "format": "patient_count"
    },
    
    # Appointment List
    "appointments": {
        "keywords": ["!randevu", "!randevular", "!appointment"],
        "description": "Günlük randevu listesi",
        "query": """
            SELECT TOP 20
                SAAT,
                HASTA_ADI,
                DOKTOR,
                BIRIM
            FROM RANDEVU
            WHERE TARIH = CAST(GETDATE() AS DATE)
            ORDER BY SAAT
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
            WHERE TARIH = CAST(GETDATE() AS DATE)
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
