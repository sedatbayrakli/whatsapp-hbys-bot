"""
Stok Sorgulama ile ilgili SQL sorguları.
"""

INVENTORY_QUERIES = {
    # Stok Arama Sorgusu
    "stock_search": {
        "keywords": ["!stok", "!ilac", "!malzeme"],
        "description": "İlaç ve malzeme stok durumu",
        "query": """
            With CTE As (
                Select StDesc=S.Description, ItmDesc=I.Description, 
                Balance=ROUND(Sum(ITS.In_Quantity - ITS.Out_Quantity), 2)
                From T_ItemsTraSummary ITS With (NOLOCK)
                Join T_ItemMast I With (NOLOCK) On I.Keyfield = ITS.Item_Key
                Join T_StorageMast S With (NOLOCK) On S.Keyfield = ITS.Storage_Key
                Where I.Description LIKE N'%{SEARCH_TERM}%'
                AND S.Description NOT LIKE N'%SANAL%'
                AND S.Description NOT LIKE N'%ORDER%'
                Group By S.Description, I.Description
                Having Sum(ITS.In_Quantity - ITS.Out_Quantity) > 0
            )
            Select 
                N'📦 *' + ISNULL(U.ItmDesc, N'Bilinmiyor') + N'*' + CHAR(13) + CHAR(10) +
                ISNULL((
                    SELECT CHAR(13) + CHAR(10) + N'   📍 ' + ISNULL(G.StDesc, N'') + N': *' + CAST(CAST(G.Balance AS int) AS varchar) + N'* Miktar'
                    FROM CTE G 
                    WHERE G.ItmDesc = U.ItmDesc 
                    ORDER BY G.Balance DESC
                    FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), N'') + CHAR(13) + CHAR(10) AS [__RAW__StokListesi]
            From (SELECT DISTINCT TOP 50 ItmDesc FROM CTE) U
            Order By U.ItmDesc
        """,
        "procedure": None,
        "format": "stock_search"
    }
}
