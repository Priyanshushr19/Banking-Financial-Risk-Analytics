# Data Dictionary — `credit_risk.duckdb`

Documents all **293 columns** across the 7 physical tables and summarizes the 5 analytical views in `data/database/credit_risk.duckdb`.

## Table: `fact_applications` (307,511 rows x 133 columns)

| Column | DuckDB Type | Origin | Leakage Category | App-Time Safe | Definition / Formula |
| --- | --- | --- | --- | --- | --- |
| `SK_ID_CURR` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | ID of loan in our sample |
| `TARGET` | `BIGINT` | Original Target Variable | Outcome Variable (Post-Origination) | False | Target variable (1 - client with payment difficulties: he/she had late payment more than X days on at least one of the first Y installments of the loan in our sample, 0 - all other cases) |
| `NAME_CONTRACT_TYPE` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Identification if loan is cash or revolving |
| `CODE_GENDER` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Gender of the client |
| `FLAG_OWN_CAR` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Flag if the client owns a car |
| `FLAG_OWN_REALTY` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Flag if client owns a house or flat |
| `CNT_CHILDREN` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Number of children the client has |
| `AMT_INCOME_TOTAL` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Income of the client |
| `AMT_CREDIT` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Credit amount of the loan |
| `AMT_ANNUITY` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Loan annuity |
| `AMT_GOODS_PRICE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | For consumer loans it is the price of the goods for which the loan is given |
| `NAME_TYPE_SUITE` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Who was accompanying client when he was applying for the loan |
| `NAME_INCOME_TYPE` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Clients income type (businessman, working, maternity leave,…) |
| `NAME_EDUCATION_TYPE` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Level of highest education the client achieved |
| `NAME_FAMILY_STATUS` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Family status of the client |
| `NAME_HOUSING_TYPE` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | What is the housing situation of the client (renting, living with parents, ...) |
| `REGION_POPULATION_RELATIVE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized population of region where client lives (higher number means the client lives in more populated region) |
| `DAYS_BIRTH` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Client's age in days at the time of application |
| `DAYS_EMPLOYED` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | How many days before the application the person started current employment |
| `DAYS_REGISTRATION` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | How many days before the application did client change his registration |
| `DAYS_ID_PUBLISH` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | How many days before the application did client change the identity document with which he applied for the loan |
| `OWN_CAR_AGE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Age of client's car |
| `FLAG_MOBIL` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide mobile phone (1=YES, 0=NO) |
| `FLAG_EMP_PHONE` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide work phone (1=YES, 0=NO) |
| `FLAG_WORK_PHONE` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide home phone (1=YES, 0=NO) |
| `FLAG_CONT_MOBILE` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Was mobile phone reachable (1=YES, 0=NO) |
| `FLAG_PHONE` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide home phone (1=YES, 0=NO) |
| `FLAG_EMAIL` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide email (1=YES, 0=NO) |
| `OCCUPATION_TYPE` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | What kind of occupation does the client have |
| `CNT_FAM_MEMBERS` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | How many family members does client have |
| `REGION_RATING_CLIENT` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Our rating of the region where client lives (1,2,3) |
| `REGION_RATING_CLIENT_W_CITY` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Our rating of the region where client lives with taking city into account (1,2,3) |
| `WEEKDAY_APPR_PROCESS_START` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | On which day of the week did the client apply for the loan |
| `HOUR_APPR_PROCESS_START` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Approximately at what hour did the client apply for the loan |
| `REG_REGION_NOT_LIVE_REGION` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Flag if client's permanent address does not match contact address (1=different, 0=same, at region level) |
| `REG_REGION_NOT_WORK_REGION` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Flag if client's permanent address does not match work address (1=different, 0=same, at region level) |
| `LIVE_REGION_NOT_WORK_REGION` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Flag if client's contact address does not match work address (1=different, 0=same, at region level) |
| `REG_CITY_NOT_LIVE_CITY` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Flag if client's permanent address does not match contact address (1=different, 0=same, at city level) |
| `REG_CITY_NOT_WORK_CITY` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Flag if client's permanent address does not match work address (1=different, 0=same, at city level) |
| `LIVE_CITY_NOT_WORK_CITY` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Flag if client's contact address does not match work address (1=different, 0=same, at city level) |
| `ORGANIZATION_TYPE` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Type of organization where client works |
| `EXT_SOURCE_1` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized score from external data source |
| `EXT_SOURCE_2` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized score from external data source |
| `EXT_SOURCE_3` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized score from external data source |
| `APARTMENTS_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `BASEMENTAREA_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `YEARS_BEGINEXPLUATATION_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `YEARS_BUILD_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `COMMONAREA_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `ELEVATORS_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `ENTRANCES_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `FLOORSMAX_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `FLOORSMIN_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `LANDAREA_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `LIVINGAPARTMENTS_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `LIVINGAREA_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `NONLIVINGAPARTMENTS_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `NONLIVINGAREA_AVG` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `APARTMENTS_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `BASEMENTAREA_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `YEARS_BEGINEXPLUATATION_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `YEARS_BUILD_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `COMMONAREA_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `ELEVATORS_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `ENTRANCES_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `FLOORSMAX_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `FLOORSMIN_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `LANDAREA_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `LIVINGAPARTMENTS_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `LIVINGAREA_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `NONLIVINGAPARTMENTS_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `NONLIVINGAREA_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `APARTMENTS_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `BASEMENTAREA_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `YEARS_BEGINEXPLUATATION_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `YEARS_BUILD_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `COMMONAREA_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `ELEVATORS_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `ENTRANCES_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `FLOORSMAX_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `FLOORSMIN_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `LANDAREA_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `LIVINGAPARTMENTS_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `LIVINGAREA_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `NONLIVINGAPARTMENTS_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `NONLIVINGAREA_MEDI` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `FONDKAPREMONT_MODE` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `HOUSETYPE_MODE` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `TOTALAREA_MODE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `WALLSMATERIAL_MODE` | `VARCHAR` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `EMERGENCYSTATE_MODE` | `BOOLEAN` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Normalized information about building where the client lives, What is average (_AVG suffix), modus (_MODE suffix), median (_MEDI suffix) apartment size, common area, living area, age of building, number of elevators, number of entrances, state of the building, number of floor |
| `OBS_30_CNT_SOCIAL_CIRCLE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | How many observation of client's social surroundings with observable 30 DPD (days past due) default |
| `DEF_30_CNT_SOCIAL_CIRCLE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | How many observation of client's social surroundings defaulted on 30 DPD (days past due)  |
| `OBS_60_CNT_SOCIAL_CIRCLE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | How many observation of client's social surroundings with observable 60 DPD (days past due) default |
| `DEF_60_CNT_SOCIAL_CIRCLE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | How many observation of client's social surroundings defaulted on 60 (days past due) DPD |
| `DAYS_LAST_PHONE_CHANGE` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | How many days before application did client change phone |
| `FLAG_DOCUMENT_2` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 2 |
| `FLAG_DOCUMENT_3` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 3 |
| `FLAG_DOCUMENT_4` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 4 |
| `FLAG_DOCUMENT_5` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 5 |
| `FLAG_DOCUMENT_6` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 6 |
| `FLAG_DOCUMENT_7` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 7 |
| `FLAG_DOCUMENT_8` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 8 |
| `FLAG_DOCUMENT_9` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 9 |
| `FLAG_DOCUMENT_10` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 10 |
| `FLAG_DOCUMENT_11` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 11 |
| `FLAG_DOCUMENT_12` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 12 |
| `FLAG_DOCUMENT_13` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 13 |
| `FLAG_DOCUMENT_14` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 14 |
| `FLAG_DOCUMENT_15` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 15 |
| `FLAG_DOCUMENT_16` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 16 |
| `FLAG_DOCUMENT_17` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 17 |
| `FLAG_DOCUMENT_18` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 18 |
| `FLAG_DOCUMENT_19` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 19 |
| `FLAG_DOCUMENT_20` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 20 |
| `FLAG_DOCUMENT_21` | `BIGINT` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Did client provide document 21 |
| `AMT_REQ_CREDIT_BUREAU_HOUR` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Number of enquiries to Credit Bureau about the client one hour before application |
| `AMT_REQ_CREDIT_BUREAU_DAY` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Number of enquiries to Credit Bureau about the client one day before application (excluding one hour before application) |
| `AMT_REQ_CREDIT_BUREAU_WEEK` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Number of enquiries to Credit Bureau about the client one week before application (excluding one day before application) |
| `AMT_REQ_CREDIT_BUREAU_MON` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Number of enquiries to Credit Bureau about the client one month before application (excluding one week before application) |
| `AMT_REQ_CREDIT_BUREAU_QRT` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Number of enquiries to Credit Bureau about the client 3 month before application (excluding one month before application) |
| `AMT_REQ_CREDIT_BUREAU_YEAR` | `DOUBLE` | Original / Cleaned Column | Group A: Application-Time Borrower Features | True | Number of enquiries to Credit Bureau about the client one day year (excluding last 3 months before application) |
| `FLAG_DAYS_EMPLOYED_ANOMALY` | `INTEGER` | Quality Flag | Group A: Application-Time Borrower Features | True | 1 if raw DAYS_EMPLOYED == 365243 (pensioner/unemployed sentinel), else 0 |
| `FLAG_ORGANIZATION_XNA` | `INTEGER` | Quality Flag | Group A: Application-Time Borrower Features | True | 1 if raw ORGANIZATION_TYPE == 'XNA', else 0 |
| `AGE_YEARS` | `DOUBLE` | Derived Application Feature | Group A: Application-Time Borrower Features | True | ROUND(-DAYS_BIRTH / 365.25, 2) |
| `EMPLOYMENT_YEARS` | `DOUBLE` | Derived Application Feature | Group A: Application-Time Borrower Features | True | ROUND(-DAYS_EMPLOYED / 365.25, 2) after nullifying 365243 sentinel |
| `CREDIT_TO_INCOME_RATIO` | `DOUBLE` | Derived Application Feature | Group A: Application-Time Borrower Features | True | AMT_CREDIT / AMT_INCOME_TOTAL (NULL if AMT_INCOME_TOTAL <= 0) |
| `ANNUITY_TO_INCOME_RATIO` | `DOUBLE` | Derived Application Feature | Group A: Application-Time Borrower Features | True | AMT_ANNUITY / AMT_INCOME_TOTAL (NULL if income <= 0 or annuity NULL) |
| `CREDIT_TO_GOODS_RATIO` | `DOUBLE` | Derived Application Feature | Group A: Application-Time Borrower Features | True | AMT_CREDIT / AMT_GOODS_PRICE (NULL if AMT_GOODS_PRICE <= 0 or NULL) |
| `ANNUITY_TO_CREDIT_RATIO` | `DOUBLE` | Derived Application Feature | Group A: Application-Time Borrower Features | True | AMT_ANNUITY / AMT_CREDIT (payment-to-principal rate) |
| `INCOME_PER_PERSON` | `DOUBLE` | Derived Application Feature | Group A: Application-Time Borrower Features | True | AMT_INCOME_TOTAL / CNT_FAM_MEMBERS (NULL if CNT_FAM_MEMBERS <= 0 or NULL) |
| `EXT_SOURCE_COUNT` | `INTEGER` | Derived Application Feature | Group A: Application-Time Borrower Features | True | Count of non-null external scores across EXT_SOURCE_1, EXT_SOURCE_2, EXT_SOURCE_3 |
| `EXT_SOURCE_MEAN` | `DOUBLE` | Derived Application Feature | Group A: Application-Time Borrower Features | True | Mean of available non-null values across EXT_SOURCE_1, EXT_SOURCE_2, EXT_SOURCE_3 |

## Table: `fact_bureau_accounts` (1,465,325 rows x 29 columns)

| Column | DuckDB Type | Origin | Leakage Category | App-Time Safe | Definition / Formula |
| --- | --- | --- | --- | --- | --- |
| `SK_ID_CURR` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | ID of loan in our sample - one loan in our sample can have 0,1,2 or more related previous credits in credit bureau  |
| `SK_ID_BUREAU` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Identifier / raw attribute preserved from source table |
| `CREDIT_ACTIVE` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Status of the Credit Bureau (CB) reported credits |
| `CREDIT_CURRENCY` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Recoded currency of the Credit Bureau credit |
| `DAYS_CREDIT` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | How many days before current application did client apply for Credit Bureau credit |
| `CREDIT_DAY_OVERDUE` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Number of days past due on CB credit at the time of application for related loan in our sample |
| `DAYS_CREDIT_ENDDATE` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Remaining duration of CB credit (in days) at the time of application in Home Credit |
| `DAYS_ENDDATE_FACT` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Days since CB credit ended at the time of application in Home Credit (only for closed credit) |
| `AMT_CREDIT_MAX_OVERDUE` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Maximal amount overdue on the Credit Bureau credit so far (at application date of loan in our sample) |
| `CNT_CREDIT_PROLONG` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | How many times was the Credit Bureau credit prolonged |
| `AMT_CREDIT_SUM` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Current credit amount for the Credit Bureau credit |
| `AMT_CREDIT_SUM_DEBT` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Current debt on Credit Bureau credit |
| `AMT_CREDIT_SUM_LIMIT` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Current credit limit of credit card reported in Credit Bureau |
| `AMT_CREDIT_SUM_OVERDUE` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Current amount overdue on Credit Bureau credit |
| `CREDIT_TYPE` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Type of Credit Bureau credit (Car, cash,...) |
| `DAYS_CREDIT_UPDATE` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | How many days before loan application did last information about the Credit Bureau credit come |
| `AMT_ANNUITY` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Annuity of the Credit Bureau credit |
| `FLAG_NEGATIVE_DEBT` | `INTEGER` | Quality Flag | Group B: Historical Credit Behavior | True | 1 if bureau AMT_CREDIT_SUM_DEBT < 0 (overpayment/credit balance), else 0 |
| `AMT_CREDIT_SUM_DEBT_NONNEG` | `DOUBLE` | Cleaned Copy | Group B: Historical Credit Behavior | True | GREATEST(AMT_CREDIT_SUM_DEBT, 0.0) when non-null; NULL preserved |
| `FLAG_NEGATIVE_LIMIT` | `INTEGER` | Quality Flag | Group B: Historical Credit Behavior | True | 1 if bureau AMT_CREDIT_SUM_LIMIT < 0, else 0 |
| `FLAG_EXTREME_BUREAU_DATE` | `INTEGER` | Quality Flag | Group B: Historical Credit Behavior | True | 1 if any bureau relative day field has /days/ > 36,500 (~100 years), else 0 |
| `DAYS_CREDIT_ENDDATE_CLEAN` | `DOUBLE` | Cleaned Copy | Group B: Historical Credit Behavior | True | DAYS_CREDIT_ENDDATE with /days/ > 36,500 replaced by NULL |
| `FLAG_POST_APPLICATION_UPDATE` | `INTEGER` | Quality Flag | Group B: Historical Credit Behavior | True | 1 if bureau DAYS_CREDIT_UPDATE > 0 (updated after current application date), else 0 |
| `FLAG_TIME_ZERO_BUREAU` | `INTEGER` | Quality Flag | Group B: Historical Credit Behavior | True | 1 if DAYS_CREDIT == 0 or DAYS_CREDIT_UPDATE == 0 or DAYS_ENDDATE_FACT == 0 (contemporaneous t=0), else 0 |
| `IS_STRICT_PRE_APP_BUREAU` | `INTEGER` | Quality Flag | Group B: Historical Credit Behavior | True | 1 if DAYS_CREDIT < 0 and (DAYS_CREDIT_UPDATE < 0 or NULL) and (DAYS_ENDDATE_FACT < 0 or NULL), else 0 |
| `IS_ACTIVE_CREDIT` | `INTEGER` | Derived Historical Indicator | Group B: Historical Credit Behavior | True | 1 if CREDIT_ACTIVE == 'Active', else 0 |
| `IS_CLOSED_CREDIT` | `INTEGER` | Derived Historical Indicator | Group B: Historical Credit Behavior | True | 1 if CREDIT_ACTIVE == 'Closed', else 0 |
| `HAS_OVERDUE_FLAG` | `INTEGER` | Derived Historical Indicator | Group B: Historical Credit Behavior | True | 1 if CREDIT_DAY_OVERDUE > 0 or AMT_CREDIT_SUM_OVERDUE > 0, else 0 |
| `BUREAU_DEBT_TO_CREDIT_RATIO` | `DOUBLE` | Derived Historical Indicator | Group B: Historical Credit Behavior | True | AMT_CREDIT_SUM_DEBT_NONNEG / AMT_CREDIT_SUM when AMT_CREDIT_SUM > 0 |

## Table: `fact_previous_applications` (1,413,701 rows x 44 columns)

| Column | DuckDB Type | Origin | Leakage Category | App-Time Safe | Definition / Formula |
| --- | --- | --- | --- | --- | --- |
| `SK_ID_PREV` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Identifier / raw attribute preserved from source table |
| `SK_ID_CURR` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | ID of loan in our sample |
| `NAME_CONTRACT_TYPE` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Contract product type (Cash loan, consumer loan [POS] ,...) of the previous application |
| `AMT_ANNUITY` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Annuity of previous application |
| `AMT_APPLICATION` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | For how much credit did client ask on the previous application |
| `AMT_CREDIT` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Final credit amount on the previous application. This differs from AMT_APPLICATION in a way that the AMT_APPLICATION is the amount for which the client initially applied for, but during our approval process he could have received different amount - AMT_CREDIT |
| `AMT_DOWN_PAYMENT` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Down payment on the previous application |
| `AMT_GOODS_PRICE` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Goods price of good that client asked for (if applicable) on the previous application |
| `WEEKDAY_APPR_PROCESS_START` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | On which day of the week did the client apply for previous application |
| `HOUR_APPR_PROCESS_START` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Approximately at what day hour did the client apply for the previous application |
| `FLAG_LAST_APPL_PER_CONTRACT` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Flag if it was last application for the previous contract. Sometimes by mistake of client or our clerk there could be more applications for one single contract |
| `NFLAG_LAST_APPL_IN_DAY` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Flag if the application was the last application per day of the client. Sometimes clients apply for more applications a day. Rarely it could also be error in our system that one application is in the database twice |
| `RATE_DOWN_PAYMENT` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Down payment rate normalized on previous credit |
| `RATE_INTEREST_PRIMARY` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Interest rate normalized on previous credit |
| `RATE_INTEREST_PRIVILEGED` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Interest rate normalized on previous credit |
| `NAME_CASH_LOAN_PURPOSE` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Purpose of the cash loan |
| `NAME_CONTRACT_STATUS` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Contract status (approved, cancelled, ...) of previous application |
| `DAYS_DECISION` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Relative to current application when was the decision about previous application made |
| `NAME_PAYMENT_TYPE` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Payment method that client chose to pay for the previous application |
| `CODE_REJECT_REASON` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Why was the previous application rejected |
| `NAME_TYPE_SUITE` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Who accompanied client when applying for the previous application |
| `NAME_CLIENT_TYPE` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Was the client old or new client when applying for the previous application |
| `NAME_GOODS_CATEGORY` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | What kind of goods did the client apply for in the previous application |
| `NAME_PORTFOLIO` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Was the previous application for CASH, POS, CAR, … |
| `NAME_PRODUCT_TYPE` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Was the previous application x-sell o walk-in |
| `CHANNEL_TYPE` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Through which channel we acquired the client on the previous application |
| `SELLERPLACE_AREA` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Selling area of seller place of the previous application |
| `NAME_SELLER_INDUSTRY` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | The industry of the seller |
| `CNT_PAYMENT` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Term of previous credit at application of the previous application |
| `NAME_YIELD_GROUP` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Grouped interest rate into small medium and high of the previous application |
| `PRODUCT_COMBINATION` | `VARCHAR` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Detailed product combination of the previous application |
| `DAYS_FIRST_DRAWING` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Relative to application date of current application when was the first disbursement of the previous application |
| `DAYS_FIRST_DUE` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Relative to application date of current application when was the first due supposed to be of the previous application |
| `DAYS_LAST_DUE_1ST_VERSION` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Relative to application date of current application when was the first due of the previous application |
| `DAYS_LAST_DUE` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Relative to application date of current application when was the last due date of the previous application |
| `DAYS_TERMINATION` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Relative to application date of current application when was the expected termination of the previous application |
| `NFLAG_INSURED_ON_APPROVAL` | `DOUBLE` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | Did the client requested insurance during the previous application |
| `FLAG_PREV_DAYS_ANOMALY` | `INTEGER` | Quality Flag | Group B: Historical Credit Behavior | True | 1 if any of 5 previous_application DAYS_* columns equaled 365243 sentinel, else 0 |
| `IS_APPROVED` | `INTEGER` | Derived Historical Indicator | Group B: Historical Credit Behavior | True | 1 if NAME_CONTRACT_STATUS == 'Approved', else 0 |
| `IS_REFUSED` | `INTEGER` | Derived Historical Indicator | Group B: Historical Credit Behavior | True | 1 if NAME_CONTRACT_STATUS == 'Refused', else 0 |
| `IS_CANCELED` | `INTEGER` | Derived Historical Indicator | Group B: Historical Credit Behavior | True | 1 if NAME_CONTRACT_STATUS == 'Canceled', else 0 |
| `IS_UNUSED_OFFER` | `INTEGER` | Derived Historical Indicator | Group B: Historical Credit Behavior | True | 1 if NAME_CONTRACT_STATUS == 'Unused offer', else 0 |
| `CREDIT_TO_APPLICATION_RATIO` | `DOUBLE` | Derived Historical Indicator | Group B: Historical Credit Behavior | True | AMT_CREDIT / AMT_APPLICATION when AMT_APPLICATION > 0 |
| `APPROVAL_AMOUNT_DIFF` | `DOUBLE` | Derived Historical Indicator | Group B: Historical Credit Behavior | True | AMT_CREDIT - AMT_APPLICATION (approved minus requested amount) |

## Table: `agg_bureau_behavior` (263,475 rows x 26 columns)

| Column | DuckDB Type | Origin | Leakage Category | App-Time Safe | Definition / Formula |
| --- | --- | --- | --- | --- | --- |
| `SK_ID_CURR` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | ID of loan in our sample - one loan in our sample can have 0,1,2 or more related previous credits in credit bureau  |
| `bureau_total_credits` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) of strict pre-application external bureau loans (IS_STRICT_PRE_APP_BUREAU=1) per SK_ID_CURR |
| `bureau_active_credits` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | SUM(IS_ACTIVE_CREDIT) across strict pre-application bureau loans |
| `bureau_closed_credits` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | SUM(IS_CLOSED_CREDIT) across strict pre-application bureau loans |
| `bureau_bad_debt_credits` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) where CREDIT_ACTIVE == 'Bad debt' (strict pre-app) |
| `bureau_sold_credits` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) where CREDIT_ACTIVE == 'Sold' (strict pre-app) |
| `bureau_overdue_credits_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | SUM(HAS_OVERDUE_FLAG) across strict pre-app bureau loans |
| `bureau_max_days_overdue` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MAX(CREDIT_DAY_OVERDUE) across strict pre-app bureau loans |
| `bureau_total_credit_sum` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Exact DECIMAL(18,4) SUM(AMT_CREDIT_SUM) stored as unrounded DOUBLE |
| `bureau_total_debt_nonneg` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Exact DECIMAL(18,4) SUM(AMT_CREDIT_SUM_DEBT_NONNEG) stored as unrounded DOUBLE |
| `bureau_total_overdue_amt` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Exact DECIMAL(18,4) SUM(AMT_CREDIT_SUM_OVERDUE) stored as unrounded DOUBLE |
| `bureau_total_credit_limit` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Exact DECIMAL(18,4) SUM(AMT_CREDIT_SUM_LIMIT) stored as unrounded DOUBLE |
| `bureau_overall_debt_to_credit_ratio` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | SUM(AMT_CREDIT_SUM_DEBT_NONNEG) / NULLIF(SUM(AMT_CREDIT_SUM), 0) across all loans (includes closed/null-debt loans; see active ratio) |
| `bureau_active_valid_debt_nonneg` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | SUM(AMT_CREDIT_SUM_DEBT_NONNEG) restricted to Active loans with AMT_CREDIT_SUM > 0 and non-null debt |
| `bureau_active_valid_credit_sum` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | SUM(AMT_CREDIT_SUM) restricted to Active loans with AMT_CREDIT_SUM > 0 and non-null debt |
| `bureau_active_debt_to_credit_ratio` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | bureau_active_valid_debt_nonneg / NULLIF(bureau_active_valid_credit_sum, 0) [Active accounts with valid debt & credit sum only] |
| `bureau_active_incomplete_debt_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Count of Active bureau loans where AMT_CREDIT_SUM_DEBT IS NULL (unknown debt preserved as NULL) |
| `bureau_active_invalid_sum_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Count of Active bureau loans where AMT_CREDIT_SUM IS NULL or <= 0 |
| `bureau_earliest_credit_days` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MIN(DAYS_CREDIT) across bureau loans |
| `bureau_most_recent_credit_days` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MAX(DAYS_CREDIT) across bureau loans |
| `bureau_total_prolongations` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | SUM(CNT_CREDIT_PROLONG) across bureau loans |
| `bureau_loans_with_bb_history` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Count of applicant's bureau loans matched in bureau_balance.csv |
| `bb_total_months_observed` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Total monthly bureau_balance observations summed across applicant's matched bureau loans |
| `bb_total_dpd_months` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Sum of months with STATUS in ('1','2','3','4','5') across matched bureau loans |
| `bb_total_severe_dpd_months` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Sum of months with STATUS in ('2','3','4','5') (DPD 31+) across matched bureau loans |
| `bb_worst_dpd_status_code` | `INTEGER` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Worst numeric DPD status code (0-5) observed in bureau_balance for matched loans |

## Table: `agg_installment_behavior` (291,643 rows x 24 columns)

| Column | DuckDB Type | Origin | Leakage Category | App-Time Safe | Definition / Formula |
| --- | --- | --- | --- | --- | --- |
| `SK_ID_CURR` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | ID of loan in our sample |
| `total_installments` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) of distinct installment obligations (SK_ID_PREV, NUM_INSTALMENT_VERSION, NUM_INSTALMENT_NUMBER) per SK_ID_CURR [Updated from raw tx count] |
| `raw_payment_transactions_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Total raw payment transaction rows across all obligations per SK_ID_CURR |
| `split_installment_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Count of installment obligations settled via 2+ payment transactions |
| `distinct_prev_loans_inst` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(DISTINCT SK_ID_PREV) in installments_payments per SK_ID_CURR |
| `paid_installments_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Count of installment obligations with non-null payment transactions (fully_paid + partially_paid) |
| `fully_paid_installments_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Count of obligations where SUM(AMT_PAYMENT) >= scheduled_amount - 0.0001 and payment date is non-null |
| `partially_paid_installments_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Count of obligations with non-null payments where SUM(AMT_PAYMENT) < scheduled_amount - 0.0001 |
| `unpaid_or_missing_installments_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Count of obligations where DAYS_ENTRY_PAYMENT IS NULL (unpaid/missing payment info) |
| `overpaid_installments_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Count of obligations where SUM(AMT_PAYMENT) > scheduled_amount + 0.0001 |
| `unpaid_or_missing_rate` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | unpaid_or_missing_installments_count / NULLIF(total_installments, 0) |
| `late_installment_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Count of fully paid obligations where chronological payment_completion_date > DAYS_INSTALMENT |
| `late_payment_rate` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | late_installment_count / NULLIF(fully_paid_installments_count, 0) [only obligations with reliable completion date] |
| `avg_payment_timing_offset_days` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | AVG(payment_completion_date - DAYS_INSTALMENT) across fully paid obligations; negative means early [Renamed from average_days_late] |
| `avg_days_late_when_late` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | AVG(payment_delay_days) FILTER (WHERE payment_delay_days > 0); NULL if never late |
| `max_days_late_when_late` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MAX(payment_delay_days) FILTER (WHERE payment_delay_days > 0); NULL if never late |
| `average_days_past_due_pos` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | AVG(GREATEST(payment_delay_days, 0)) across fully paid obligations |
| `maximum_days_late` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MAX(GREATEST(payment_delay_days, 0)) across fully paid obligations |
| `total_scheduled_amount` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Exact DECIMAL(18,4) SUM(scheduled_amount) counted once per obligation (no split double-counting), stored as DOUBLE |
| `total_payment_amount` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Exact DECIMAL(18,4) SUM(AMT_PAYMENT) stored as unrounded DOUBLE |
| `payment_to_scheduled_ratio` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | total_payment_amount / NULLIF(total_scheduled_amount, 0) |
| `underpayment_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Count of partially paid obligations where SUM(AMT_PAYMENT) < scheduled_amount - 0.0001 (excludes split-payment false positives) |
| `underpayment_rate` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | underpayment_count / NULLIF(paid_installments_count, 0) |
| `total_underpayment_amount` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Exact DECIMAL(18,4) SUM(scheduled_amount - total_amount_paid) across underpaid obligations, stored as DOUBLE |

## Table: `agg_pos_behavior` (289,444 rows x 16 columns)

| Column | DuckDB Type | Origin | Leakage Category | App-Time Safe | Definition / Formula |
| --- | --- | --- | --- | --- | --- |
| `SK_ID_CURR` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | ID of loan in our sample |
| `total_pos_records` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) of POS_CASH_balance monthly records per SK_ID_CURR |
| `valid_dpd_records_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(SK_DPD) valid non-null DPD observations in POS_CASH_balance |
| `valid_dpd_def_records_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(SK_DPD_DEF) valid non-null DPD_DEF observations in POS_CASH_balance |
| `distinct_prev_loans_pos` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(DISTINCT SK_ID_PREV) in POS_CASH_balance per SK_ID_CURR |
| `maximum_dpd` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MAX(SK_DPD) across POS cash monthly records |
| `average_dpd` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | AVG(SK_DPD) across POS cash monthly records |
| `delinquent_record_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) where SK_DPD > 0 in POS_CASH_balance |
| `delinquency_rate` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | delinquent_record_count / NULLIF(COUNT(SK_DPD), 0) [valid DPD denominator] |
| `maximum_dpd_def` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MAX(SK_DPD_DEF) across POS cash monthly records |
| `average_dpd_def` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | AVG(SK_DPD_DEF) across POS cash monthly records |
| `delinquent_def_record_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) where SK_DPD_DEF > 0 in POS_CASH_balance |
| `delinquency_def_rate` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | delinquent_def_record_count / NULLIF(COUNT(SK_DPD_DEF), 0) |
| `completed_pos_months` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) where NAME_CONTRACT_STATUS == 'Completed' |
| `active_pos_months` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) where NAME_CONTRACT_STATUS == 'Active' |
| `most_recent_pos_month` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MAX(MONTHS_BALANCE) in POS_CASH_balance |

## Table: `agg_credit_card_behavior` (86,905 rows x 21 columns)

| Column | DuckDB Type | Origin | Leakage Category | App-Time Safe | Definition / Formula |
| --- | --- | --- | --- | --- | --- |
| `SK_ID_CURR` | `BIGINT` | Original / Cleaned Column | Group B: Historical Credit Behavior | True | ID of loan in our sample |
| `total_cc_months` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) of credit_card_balance monthly rows per SK_ID_CURR |
| `valid_cc_dpd_months_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(SK_DPD) valid non-null DPD observations in credit_card_balance |
| `valid_cc_dpd_def_months_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(SK_DPD_DEF) valid non-null DPD_DEF observations in credit_card_balance |
| `distinct_cc_accounts` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(DISTINCT SK_ID_PREV) in credit_card_balance |
| `avg_cc_balance` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | AVG(CAST(AMT_BALANCE AS DECIMAL(18,4))) across credit card months (unrounded DOUBLE) |
| `max_cc_balance` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MAX(AMT_BALANCE) across credit card months |
| `avg_cc_credit_limit` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | AVG(CAST(AMT_CREDIT_LIMIT_ACTUAL AS DECIMAL(18,4))) across credit card months |
| `valid_limit_months_count` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) where AMT_CREDIT_LIMIT_ACTUAL > 0 |
| `avg_credit_utilization` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | AVG(AMT_BALANCE / AMT_CREDIT_LIMIT_ACTUAL) restricted to AMT_CREDIT_LIMIT_ACTUAL > 0 (uncapped >1.0) |
| `max_credit_utilization` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MAX(AMT_BALANCE / AMT_CREDIT_LIMIT_ACTUAL) restricted to AMT_CREDIT_LIMIT_ACTUAL > 0 (uncapped >1.0) |
| `total_cc_drawings` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Exact DECIMAL(18,4) SUM(AMT_DRAWINGS_CURRENT) stored as unrounded DOUBLE |
| `total_cc_atm_drawings` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Exact DECIMAL(18,4) SUM(AMT_DRAWINGS_ATM_CURRENT) stored as DOUBLE; NULL preserved if all months NULL |
| `total_cc_payments` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | Exact DECIMAL(18,4) SUM(AMT_PAYMENT_TOTAL_CURRENT) stored as unrounded DOUBLE |
| `max_cc_dpd` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MAX(SK_DPD) on credit card monthly records |
| `avg_cc_dpd` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | AVG(SK_DPD) on credit card monthly records |
| `cc_delinquent_months` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) where SK_DPD > 0 in credit_card_balance |
| `cc_delinquency_rate` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | cc_delinquent_months / NULLIF(COUNT(SK_DPD), 0) [valid DPD denominator] |
| `max_cc_dpd_def` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | MAX(SK_DPD_DEF) on credit card monthly records |
| `cc_delinquent_def_months` | `BIGINT` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | COUNT(*) where SK_DPD_DEF > 0 in credit_card_balance |
| `cc_delinquency_def_rate` | `DOUBLE` | Engineered Behavioral Feature | Group B: Historical Credit Behavior | True | cc_delinquent_def_months / NULLIF(COUNT(SK_DPD_DEF), 0) |

## Analytical Views

### `vw_application_risk_overview` (307,511 rows x 37 columns)
- **Business Meaning:** Applicant-level demographics, contract terms, affordability ratios, external scores, and TARGET.
- **Columns:** `SK_ID_CURR`, `TARGET`, `NAME_CONTRACT_TYPE`, `CODE_GENDER`, `FLAG_OWN_CAR`, `FLAG_OWN_REALTY`, `AGE_YEARS`, `EMPLOYMENT_YEARS`, `FLAG_DAYS_EMPLOYED_ANOMALY`, `NAME_INCOME_TYPE`, `NAME_EDUCATION_TYPE`, `NAME_FAMILY_STATUS`, `NAME_HOUSING_TYPE`, `OCCUPATION_TYPE`, `ORGANIZATION_TYPE`, `FLAG_ORGANIZATION_XNA`, `CNT_CHILDREN`, `CNT_FAM_MEMBERS`, `AMT_INCOME_TOTAL`, `INCOME_PER_PERSON`, `AMT_CREDIT`, `AMT_ANNUITY`, `AMT_GOODS_PRICE`, `CREDIT_TO_INCOME_RATIO`, `ANNUITY_TO_INCOME_RATIO`, `CREDIT_TO_GOODS_RATIO`, `ANNUITY_TO_CREDIT_RATIO`, `EXT_SOURCE_1`, `EXT_SOURCE_2`, `EXT_SOURCE_3`, `EXT_SOURCE_MEAN`, `EXT_SOURCE_COUNT`, `REGION_RATING_CLIENT`, `REGION_RATING_CLIENT_W_CITY`, `AMT_REQ_CREDIT_BUREAU_MON`, `AMT_REQ_CREDIT_BUREAU_QRT`, `AMT_REQ_CREDIT_BUREAU_YEAR`

### `vw_borrower_credit_profile` (307,511 rows x 40 columns)
- **Business Meaning:** Unified 360-degree borrower profile joining application, bureau, previous applications, installments, POS, and credit card summaries.
- **Columns:** `SK_ID_CURR`, `TARGET`, `NAME_CONTRACT_TYPE`, `AGE_YEARS`, `AMT_INCOME_TOTAL`, `AMT_CREDIT`, `CREDIT_TO_INCOME_RATIO`, `EXT_SOURCE_MEAN`, `has_bureau_history`, `has_prev_app_history`, `has_installment_history`, `has_pos_history`, `has_credit_card_history`, `bureau_total_credits`, `bureau_active_credits`, `bureau_closed_credits`, `bureau_total_debt_nonneg`, `bureau_total_credit_sum`, `bureau_active_debt_to_credit_ratio`, `bureau_overall_debt_to_credit_ratio`, `bureau_total_overdue_amt`, `bb_worst_dpd_status_code`, `prev_application_count`, `prev_approved_count`, `prev_refused_count`, `prev_canceled_count`, `prev_approval_rate`, `prev_refusal_rate`, `prev_avg_credit_to_app_ratio`, `total_installments`, `late_payment_rate`, `avg_days_late_when_late`, `payment_to_scheduled_ratio`, `underpayment_rate`, `unpaid_or_missing_rate`, `pos_maximum_dpd`, `pos_delinquency_rate`, `cc_avg_utilization`, `cc_max_utilization`, `cc_delinquency_rate`

### `vw_repayment_behavior` (307,511 rows x 42 columns)
- **Business Meaning:** Historical repayment discipline and delinquency metrics across installments, POS cash, and credit cards.
- **Columns:** `SK_ID_CURR`, `TARGET`, `NAME_CONTRACT_TYPE`, `AMT_CREDIT`, `AMT_INCOME_TOTAL`, `total_installments`, `raw_payment_transactions_count`, `split_installment_count`, `paid_installments_count`, `fully_paid_installments_count`, `partially_paid_installments_count`, `unpaid_or_missing_installments_count`, `unpaid_or_missing_rate`, `late_installment_count`, `late_payment_rate`, `avg_payment_timing_offset_days`, `avg_days_late_when_late`, `max_days_late_when_late`, `maximum_days_late`, `total_scheduled_amount`, `total_payment_amount`, `payment_to_scheduled_ratio`, `underpayment_count`, `underpayment_rate`, `total_underpayment_amount`, `total_pos_records`, `pos_valid_dpd_records_count`, `pos_maximum_dpd`, `pos_average_dpd`, `pos_delinquency_rate`, `pos_maximum_dpd_def`, `pos_delinquency_def_rate`, `total_cc_months`, `cc_valid_limit_months_count`, `avg_cc_balance`, `max_cc_balance`, `cc_avg_utilization`, `cc_max_utilization`, `max_cc_dpd`, `cc_delinquency_rate`, `max_cc_dpd_def`, `cc_delinquency_def_rate`

### `vw_credit_exposure` (307,511 rows x 29 columns)
- **Business Meaning:** External bureau credit limits/debt/overdue and internal previous requested/granted credit volumes.
- **Columns:** `SK_ID_CURR`, `TARGET`, `AMT_INCOME_TOTAL`, `current_loan_credit`, `current_loan_annuity`, `bureau_total_credits`, `bureau_active_credits`, `bureau_closed_credits`, `bureau_bad_debt_credits`, `bureau_sold_credits`, `bureau_overdue_credits_count`, `bureau_max_days_overdue`, `bureau_total_credit_sum`, `bureau_total_debt_nonneg`, `bureau_total_overdue_amt`, `bureau_total_credit_limit`, `bureau_overall_debt_to_credit_ratio`, `bureau_active_valid_debt_nonneg`, `bureau_active_valid_credit_sum`, `bureau_active_debt_to_credit_ratio`, `bureau_active_incomplete_debt_count`, `bureau_active_invalid_sum_count`, `prev_total_requested_amount`, `prev_total_granted_amount`, `prev_approved_credit_amount`, `prev_refused_requested_amount`, `avg_cc_credit_limit`, `avg_cc_balance`, `avg_credit_utilization`

### `vw_borrower_risk_segments` (307,511 rows x 17 columns)
- **Business Meaning:** Rule-based borrower risk segments (age, income, external score, bureau leverage, repayment behavior tiers).
- **Columns:** `SK_ID_CURR`, `TARGET`, `NAME_CONTRACT_TYPE`, `NAME_INCOME_TYPE`, `OCCUPATION_TYPE`, `AMT_INCOME_TOTAL`, `AMT_CREDIT`, `CREDIT_TO_INCOME_RATIO`, `EXT_SOURCE_MEAN`, `bureau_active_debt_to_credit_ratio`, `late_payment_rate`, `pos_delinquency_rate`, `age_band`, `income_tier`, `external_score_band`, `bureau_leverage_band`, `repayment_behavior_tier`
