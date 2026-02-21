INVENTORY_QUERIES = {
    # Stock Search
    "stock_search": {
        "keywords": ["!stok", "!ilac", "!malzeme"],
        "description": "İlaç ve malzeme stok durumu",
        "query": """
            exec sp_executesql N'
            With CTE As (
                Select StDesc,ItmCode,ItmDesc,ItmClassDesc,In_Quantity=Sum(In_Quantity),Out_Quantity=Sum(Out_Quantity),MaxLevel=Max(MaxLvl),IdealLevel=Max(IdealLvl),
                Balance=ROUND(Sum(Balance),6),Critical=Max(CriticalLvl),IsCritical=Isnull(Case When (Max(CriticalLvl) >= Sum(Balance)) Then 1 Else 0 End,0),Exp_Date=Min(Exp_Date),
                Moh_Price=Max(ISNULL(Moh_Price,0)),MainUnit_Code=Max(MainUnit_Code),MedDesc=M.Description,T.ItmType,T.ItmGrpDesc,T.ItmSGrpDesc,
                Price_Last=(Select Top 1 Unit_Price From T_ItemLastPrice Where Client_Key Is Not Null And Item_Key=T.Item_Key Order By Date_ Desc),
                Price_Avg=(Select ROUND(AVG(Unit_Price),6) From T_ItemLastPrice Where Client_Key Is Not Null And Item_Key=T.Item_Key),
                Price_Avg2=Max(ISNULL(Price_Avg2,0)),Lot_Active=ISNULL(Lot_Active,0)
                From(
                    Select ITS.*,I.Lot_Active,Balance=(ITS.In_Quantity-ITS.Out_Quantity),CriticalLvl=ICL.Critical_Quantity,MaxLvl=ICL.Max_Quantity,IdealLvl=ICL.Ideal_Quantity,
                    IsCritical=Case When (ICL.Critical_Quantity >= (ITS.In_Quantity-ITS.Out_Quantity)) Then 1 Else 0 End,
                    ItmCode=I.Code,ItmDesc=I.Description,ItmClassDesc=ICM.Description,StDesc=S.Description,MainUnit_Code=I.MainUnit_Code,I.Main_Factor_Key,ItmType=I.Type_,ItmGrpDesc=ItmG.Description,ItmSGrpDesc=ItmSG.Description,
                    Exp_Date=(Select Min(Expire_Date) From T_ItemsTra Where ITS.Item_Key=Item_Key And ITS.Party_No=Party_No And Expire_Date Is Not Null),
                    Price_Avg2=0,
                    Moh_Price=(Select Max(MP.Price) From T_MedicPrice MP Join T_MedicMast M On M.Keyfield=MP.Master_Key And M.Item_Key=ITS.Item_Key Where MP.Price_Type_Key=3)
                    From T_ItemsTraSummary ITS With (NOLOCK)
                    Join T_ItemMast I With (NOLOCK) On I.Keyfield=ITS.Item_Key And I.Type_ In (1,2,4,5,3)
                    Left Join T_ItemClassMast ICM On ICM.Keyfield=I.Item_Class_Key
                    Left Join T_ItemStoragelLevels ICL On ICL.Master_Key=ITS.Item_Key And ICL.Storage_Key=ITS.Storage_Key
                    Join T_StorageMast S On S.Keyfield=ITS.Storage_Key
                    Left Join T_ItemGroupMast ItmG On ItmG.Keyfield=I.Group_Key
                    Left Join T_ItemSubGroupMast ItmSG On ItmSG.Keyfield=I.Sub_Group_Key
                    Where ITS.Storage_Key Is Not Null And ITS.Item_Key Is Not Null
                    And I.Description LIKE N''%{SEARCH_TERM}%''
                    And S.Description NOT LIKE N''%SANAL%''
                    And S.Description NOT LIKE N''%ORDER%''
                ) T
                Left Join T_MedicineMast M On M.Keyfield=T.Main_Factor_Key
                Group By StDesc,ItmCode,ItmDesc,M.Description,Lot_Active,ItmType,Item_Key,ItmClassDesc,ItmGrpDesc,ItmSGrpDesc
                Having Sum(Balance) > 0
            )
            Select 
                N''📦 *'' + ISNULL(U.ItmDesc, N''Bilinmiyor'') + N''*'' + CHAR(13) + CHAR(10) +
                (
                    SELECT CHAR(13) + CHAR(10) + N''   📍 '' + ISNULL(G.StDesc, N'''') + N'': *'' + CAST(CAST(G.Balance AS int) AS varchar) + N''* Miktar''
                    FROM CTE G 
                    WHERE G.ItmDesc = U.ItmDesc 
                    ORDER BY G.Balance DESC
                    FOR XML PATH(''''), TYPE
                ).value(''.'', ''NVARCHAR(MAX)'') + CHAR(13) + CHAR(10) AS [__RAW__StokListesi]
            From (SELECT DISTINCT TOP 50 ItmDesc FROM CTE) U
            Order By U.ItmDesc
            '
        """,
        "procedure": None,
        "format": "stock_search"
    }
}
