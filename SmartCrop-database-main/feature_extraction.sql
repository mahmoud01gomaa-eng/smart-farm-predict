SELECT
    A.Crop_Year AS crop_year,
    D.Latitude AS centroid_lat,
    D.Longitude AS centroid_lon,
    D.Elevation_M AS elevation_m,
    S.Soil_pH_0_5cm AS soil_ph_h2o_0_5cm,
    S.Soil_Total_Nitrogen_0_5cm AS soil_total_n_g_kg_0_5cm,
    S.Soil_Organic_Carbon_0_5cm AS soil_soc_g_kg_0_5cm,
    S.Soil_CEC_0_5cm AS soil_cec_cmol_kg_0_5cm,
    S.Soil_Clay_Pct_0_5cm AS soil_clay_pct_0_5cm,
    S.Soil_Sand_Pct_0_5cm AS soil_sand_pct_0_5cm,
    S.Soil_Bulk_Density_0_5cm AS soil_bulk_density_kg_dm3_0_5cm,
    S.Soil_Organic_Carbon_Density_0_5cm AS soil_org_c_density_kg_m3_0_5cm,
    S.Soil_Coarse_Fragments_Pct_0_5cm AS soil_coarse_frag_pct_0_5cm,
    W.Mean_Temperature_C AS temp_mean_c,
    W.Maximum_Temperature_C AS temp_max_c,
    W.Minimum_Temperature_C AS temp_min_c,
    W.Humidity_Pct AS humidity_pct,
    W.Rainfall_MM AS rainfall_mm,
    W.Rainfall_Daily_Proxy_MM_Per_Day AS rain_days_proxy_mm_per_day,
    W.Solar_Radiation_MJ_M2_Day AS solar_mj_m2_day,
    W.Wind_Speed_M_S AS wind_m_s,
    A.Season AS season
FROM AGRICULTURAL_RECORD A
JOIN DISTRICT D ON A.District_Key = D.District_Key
JOIN SOIL_PROFILE S ON D.District_Key = S.District_Key
JOIN WEATHER W ON A.Record_ID = W.Record_ID
ORDER BY A.Record_ID