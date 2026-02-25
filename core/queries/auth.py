"""
Şifre sıfırlama ve kimlik doğrulama ile ilgili SQL sorguları.
"""

# TCKN ile kullanıcıyı ve bilgilerini bul
GET_USER_BY_SSN = """
SELECT 
    CAST(ISNULL(pm.Name, '') + ' ' + ISNULL(pm.Surname, '') AS NVARCHAR(MAX)) as FullName,
    pm.SSN,
    um.Code,
    um.Description,
    um.Person_Key as UserKey
FROM T_UserMast um WITH (NOLOCK)
LEFT JOIN T_PersonMast pm WITH (NOLOCK) ON um.Person_Key = pm.Keyfield
WHERE pm.SSN = '{SSN}' AND pm.Is_Active = 1
"""

# Şifre güncelleme
UPDATE_PASSWORD = """
UPDATE T_UserMast
SET Login_Password = '{NEW_PASSWORD}'
WHERE Person_Key = {USER_KEY}
"""
