"""
Şifre sıfırlama ve kimlik doğrulama ile ilgili SQL sorguları.
"""

# TCKN veya Kullanıcı Adı (Code) ile kullanıcıyı bul
GET_USER_BY_INPUT = """
SELECT 
    CAST(ISNULL(pm.Name, '') + ' ' + ISNULL(pm.Surname, '') AS NVARCHAR(MAX)) as FullName,
    pm.SSN,
    ISNULL(pm.Mobile_Tel1, '') AS Phone,
    um.Code,
    um.Description,
    um.Person_Key as UserKey
FROM T_UserMast um WITH (NOLOCK)
LEFT JOIN T_PersonMast pm WITH (NOLOCK) ON um.Person_Key = pm.Keyfield
WHERE (pm.SSN = '{INPUT}' OR um.Code = '{INPUT}') AND pm.Is_Active = 1
"""

# Şifre güncelleme
UPDATE_PASSWORD = """
UPDATE T_UserMast
SET Login_Password = '{NEW_PASSWORD}'
WHERE Person_Key = {USER_KEY}
"""
