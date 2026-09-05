-- =============================================================================
-- ZeonWay — EV Models Seed Data (Indian Market)
-- Source: Gemini-generated, manually reviewed
-- Run in Supabase SQL Editor after Step 1-4 scripts
-- =============================================================================

INSERT INTO public.ev_models (manufacturer, model_name, variant, battery_capacity_kwh, usable_battery_capacity_kwh, real_world_range_km, connector_type, max_dc_charging_power_kw, max_ac_charging_power_kw, is_active, source) VALUES
-- TATA MOTORS
('Tata Motors', 'Tiago EV', 'Medium Range', 19.2, 17.6, 200, 'CCS2', 25.0, 3.3, true, 'manual_seed_v1'),
('Tata Motors', 'Tiago EV', 'Long Range', 24.0, 22.1, 250, 'CCS2', 25.0, 7.2, true, 'manual_seed_v1'),
('Tata Motors', 'Tigor EV', 'XZ+ Lux', 26.0, 23.9, 250, 'CCS2', 50.0, 7.2, true, 'manual_seed_v1'),
('Tata Motors', 'Punch EV', 'Medium Range', 25.0, 23.0, 252, 'CCS2', 30.0, 7.2, true, 'manual_seed_v1'),
('Tata Motors', 'Punch EV', 'Long Range', 35.0, 32.2, 337, 'CCS2', 50.0, 7.2, true, 'manual_seed_v1'),
('Tata Motors', 'Nexon EV', 'Prime (2020)', 30.2, 28.0, 250, 'CCS2', 50.0, 3.3, false, 'manual_seed_v1'),
('Tata Motors', 'Nexon EV', 'Max (2022)', 40.5, 38.0, 350, 'CCS2', 50.0, 7.2, false, 'manual_seed_v1'),
('Tata Motors', 'Nexon EV', 'Medium Range (Facelift)', 40.5, 37.3, 372, 'CCS2', 70.0, 7.2, true, 'manual_seed_v1'),
('Tata Motors', 'Nexon EV', 'Long Range (Facelift)', 45.0, 41.4, 391, 'CCS2', 70.0, 7.2, true, 'manual_seed_v1'),
('Tata Motors', 'Curvv EV', 'Medium Range', 45.0, 41.4, 402, 'CCS2', 70.0, 7.2, true, 'manual_seed_v1'),
('Tata Motors', 'Curvv EV', 'Long Range', 55.0, 50.6, 468, 'CCS2', 70.0, 7.2, true, 'manual_seed_v1'),
('Tata Motors', 'Harrier EV', '65 RWD', 65.0, 59.8, 430, 'CCS2', 100.0, 7.2, true, 'manual_seed_v1'),
('Tata Motors', 'Harrier EV', '75 RWD', 75.0, 69.0, 502, 'CCS2', 150.0, 11.0, true, 'manual_seed_v1'),
('Tata Motors', 'Harrier EV', '75 AWD', 75.0, 69.0, 480, 'CCS2', 150.0, 11.0, true, 'manual_seed_v1'),

-- MAHINDRA
('Mahindra', 'XUV400', 'EC', 34.5, 31.7, 300, 'CCS2', 50.0, 3.3, true, 'manual_seed_v1'),
('Mahindra', 'XUV400', 'EL', 39.4, 36.2, 365, 'CCS2', 50.0, 7.2, true, 'manual_seed_v1'),
('Mahindra', 'BE 6', 'Standard Range (Pack 1)', 59.0, 54.3, 445, 'CCS2', 140.0, 11.0, true, 'manual_seed_v1'),
('Mahindra', 'BE 6', 'Long Range (Pack 3)', 79.0, 72.7, 546, 'CCS2', 175.0, 11.0, true, 'manual_seed_v1'),
('Mahindra', 'XEV 9e', 'Standard Range (Pack 1)', 59.0, 54.3, 434, 'CCS2', 140.0, 11.0, true, 'manual_seed_v1'),
('Mahindra', 'XEV 9e', 'Long Range (Pack 3)', 79.0, 72.7, 525, 'CCS2', 175.0, 11.0, true, 'manual_seed_v1'),
('Mahindra', 'XUV 3XO EV', 'Medium Range', 34.5, 31.7, 300, 'CCS2', 50.0, 7.2, true, 'manual_seed_v1'),
('Mahindra', 'XUV 3XO EV', 'Long Range', 38.4, 35.3, 359, 'CCS2', 70.0, 7.2, true, 'manual_seed_v1'),

-- MG MOTOR
('MG Motor', 'Comet EV', 'Standard', 17.3, 15.9, 184, 'AC Only', 0.0, 3.3, true, 'manual_seed_v1'),
('MG Motor', 'ZS EV', '2022 Model', 44.5, 41.0, 335, 'CCS2', 50.0, 7.4, false, 'manual_seed_v1'),
('MG Motor', 'ZS EV', '2023 Facelift', 50.3, 46.3, 369, 'CCS2', 76.0, 7.4, false, 'manual_seed_v1'),
('MG Motor', 'Windsor EV', 'Excite', 38.0, 35.0, 330, 'CCS2', 40.0, 7.4, true, 'manual_seed_v1'),
('MG Motor', 'Windsor EV Pro', 'Exclusive', 52.9, 48.7, 430, 'CCS2', 60.0, 7.4, true, 'manual_seed_v1'),

-- HYUNDAI
('Hyundai', 'Kona Electric', 'Premium', 39.2, 36.0, 362, 'CCS2', 50.0, 7.2, false, 'manual_seed_v1'),
('Hyundai', 'Ioniq 5', 'AWD', 72.6, 66.8, 505, 'CCS2', 175.0, 11.0, true, 'manual_seed_v1'),
('Hyundai', 'Creta Electric', 'Executive', 42.0, 38.6, 312, 'CCS2', 50.0, 11.0, true, 'manual_seed_v1'),
('Hyundai', 'Creta Electric', 'Long Range', 51.4, 47.3, 378, 'CCS2', 100.0, 11.0, true, 'manual_seed_v1'),

-- KIA
('Kia', 'EV6', 'GT-Line AWD', 77.4, 71.2, 530, 'CCS2', 258.0, 11.0, true, 'manual_seed_v1'),
('Kia', 'EV9', 'GT-Line AWD', 99.8, 91.9, 449, 'CCS2', 210.0, 11.0, true, 'manual_seed_v1'),
('Kia', 'Carens Clavis EV', 'Standard Range', 42.0, 38.6, 337, 'CCS2', 50.0, 11.0, true, 'manual_seed_v1'),
('Kia', 'Carens Clavis EV', 'Long Range', 51.4, 47.3, 392, 'CCS2', 100.0, 11.0, true, 'manual_seed_v1'),
('Kia', 'Syros EV', 'Standard Range', 30.0, 27.6, 265, 'CCS2', 60.0, 11.0, true, 'manual_seed_v1'),
('Kia', 'Syros EV', 'Long Range', 45.0, 41.4, 421, 'CCS2', 100.0, 11.0, true, 'manual_seed_v1'),

-- BYD
('BYD', 'Atto 3', 'Standard', 60.48, 55.6, 417, 'CCS2', 88.0, 7.0, true, 'manual_seed_v1'),
('BYD', 'e6', 'MPV', 71.7, 66.0, 416, 'CCS2', 80.0, 7.0, false, 'manual_seed_v1'),
('BYD', 'Seal', 'Dynamic RWD', 61.44, 56.5, 408, 'CCS2', 150.0, 7.0, true, 'manual_seed_v1'),
('BYD', 'Seal', 'Performance AWD', 82.56, 76.0, 464, 'CCS2', 150.0, 11.0, true, 'manual_seed_v1'),
('BYD', 'Sealion 7', 'Premium RWD', 82.56, 76.0, 454, 'CCS2', 150.0, 11.0, true, 'manual_seed_v1'),
('BYD', 'Sealion 7', 'Performance AWD', 82.56, 76.0, 434, 'CCS2', 150.0, 11.0, true, 'manual_seed_v1'),

-- CITROEN
('Citroen', 'eC3', 'Standard', 29.2, 26.9, 256, 'AC Only', 0.0, 3.3, true, 'manual_seed_v1'),
-- NOTE: eC3 Long Range variant existence in India is unconfirmed — kept as false until verified
('Citroen', 'eC3', 'Long Range', 38.0, 35.0, 324, 'CCS2', 50.0, 7.2, false, 'manual_seed_v1'),

-- BMW
('BMW', 'i4', 'eDrive40', 83.9, 77.2, 472, 'CCS2', 205.0, 11.0, true, 'manual_seed_v1'),
('BMW', 'i4', 'M50', 83.9, 77.2, 417, 'CCS2', 205.0, 11.0, true, 'manual_seed_v1'),
('BMW', 'i5', 'eDrive40', 81.2, 74.7, 466, 'CCS2', 205.0, 11.0, true, 'manual_seed_v1'),
('BMW', 'i5', 'M60 xDrive', 81.2, 74.7, 413, 'CCS2', 205.0, 11.0, true, 'manual_seed_v1'),
('BMW', 'i7', 'xDrive60', 101.7, 93.6, 500, 'CCS2', 195.0, 11.0, true, 'manual_seed_v1'),
('BMW', 'iX', 'xDrive40', 76.6, 70.5, 340, 'CCS2', 150.0, 11.0, true, 'manual_seed_v1'),
('BMW', 'iX', 'xDrive50', 111.5, 102.6, 508, 'CCS2', 200.0, 11.0, true, 'manual_seed_v1'),

-- MINI
('MINI', 'Cooper SE', '2020-2023', 32.6, 30.0, 216, 'CCS2', 50.0, 11.0, false, 'manual_seed_v1'),
('MINI', 'Cooper Electric', 'E', 40.7, 37.5, 233, 'CCS2', 75.0, 11.0, true, 'manual_seed_v1'),
('MINI', 'Cooper Electric', 'SE', 40.7, 37.5, 244, 'CCS2', 75.0, 11.0, true, 'manual_seed_v1'),
('MINI', 'Countryman Electric', 'SE ALL4', 64.6, 59.4, 370, 'CCS2', 130.0, 22.0, true, 'manual_seed_v1'),

-- MERCEDES-BENZ
('Mercedes-Benz', 'EQB', '350 4MATIC', 66.5, 61.2, 338, 'CCS2', 100.0, 11.0, true, 'manual_seed_v1'),
('Mercedes-Benz', 'EQS', '580 4MATIC', 107.8, 99.2, 578, 'CCS2', 200.0, 22.0, true, 'manual_seed_v1'),
('Mercedes-Benz', 'EQS SUV', '580 4MATIC', 107.8, 99.2, 528, 'CCS2', 200.0, 22.0, true, 'manual_seed_v1'),
('Mercedes-Benz', 'EQE', '350', 90.6, 83.4, 472, 'CCS2', 170.0, 22.0, true, 'manual_seed_v1'),
('Mercedes-Benz', 'EQE SUV', '500 4MATIC', 90.6, 83.4, 440, 'CCS2', 170.0, 22.0, true, 'manual_seed_v1'),

-- AUDI
('Audi', 'Q8 e-tron', '50', 89.0, 81.9, 393, 'CCS2', 150.0, 11.0, true, 'manual_seed_v1'),
('Audi', 'Q8 e-tron', '55', 114.0, 104.9, 480, 'CCS2', 170.0, 11.0, true, 'manual_seed_v1'),
('Audi', 'SQ8 e-tron', 'Standard', 114.0, 104.9, 439, 'CCS2', 170.0, 11.0, true, 'manual_seed_v1'),
('Audi', 'e-tron GT', 'quattro', 93.4, 85.9, 385, 'CCS2', 270.0, 11.0, true, 'manual_seed_v1'),
('Audi', 'RS e-tron GT', 'Standard', 93.4, 85.9, 358, 'CCS2', 270.0, 11.0, true, 'manual_seed_v1'),

-- VOLVO
('Volvo', 'XC40 Recharge', 'Twin Motor (2022-2023)', 78.0, 71.8, 334, 'CCS2', 150.0, 11.0, false, 'manual_seed_v1'),
('Volvo', 'C40 Recharge', 'Twin Motor (2023)', 78.0, 71.8, 424, 'CCS2', 150.0, 11.0, false, 'manual_seed_v1'),
('Volvo', 'EX40', 'Single Motor Extended Range', 82.0, 75.4, 472, 'CCS2', 150.0, 11.0, true, 'manual_seed_v1'),
('Volvo', 'EC40', 'Twin Motor', 82.0, 75.4, 426, 'CCS2', 150.0, 11.0, true, 'manual_seed_v1'),
('Volvo', 'EX30', 'Single Motor Extended Range', 69.0, 63.5, 384, 'CCS2', 153.0, 11.0, true, 'manual_seed_v1'),

-- PORSCHE
('Porsche', 'Taycan', 'Base', 79.2, 72.9, 345, 'CCS2', 225.0, 11.0, true, 'manual_seed_v1'),
('Porsche', 'Taycan', '4S', 97.0, 89.2, 418, 'CCS2', 270.0, 11.0, true, 'manual_seed_v1'),
('Porsche', 'Taycan', 'GTS', 97.0, 89.2, 403, 'CCS2', 270.0, 11.0, true, 'manual_seed_v1'),
('Porsche', 'Taycan', 'Turbo GT', 97.0, 89.2, 390, 'CCS2', 320.0, 11.0, true, 'manual_seed_v1'),
('Porsche', 'Macan Electric', '4', 100.0, 92.0, 490, 'CCS2', 270.0, 11.0, true, 'manual_seed_v1'),
('Porsche', 'Macan Electric', 'Turbo', 100.0, 92.0, 473, 'CCS2', 270.0, 11.0, true, 'manual_seed_v1'),

-- LEXUS
('Lexus', 'RZ', '450e', 71.4, 65.7, 352, 'CCS2', 150.0, 6.6, true, 'manual_seed_v1'),

-- JAGUAR
('Jaguar', 'I-Pace', 'SE/HSE', 90.0, 82.8, 376, 'CCS2', 100.0, 7.0, false, 'manual_seed_v1'),

-- VINFAST
('VinFast', 'VF 7', 'Eco/Plus', 70.8, 65.1, 360, 'CCS2', 96.0, 11.0, true, 'manual_seed_v1'),
('VinFast', 'VF 6', 'Eco/Plus', 59.6, 54.8, 384, 'CCS2', 90.0, 11.0, true, 'manual_seed_v1'),

-- ROLLS-ROYCE
('Rolls-Royce', 'Spectre', 'Standard', 102.0, 93.8, 424, 'CCS2', 195.0, 22.0, true, 'manual_seed_v1'),

-- MARUTI SUZUKI
('Maruti Suzuki', 'e Vitara', 'Delta+', 49.0, 45.1, 262, 'CCS2', 70.0, 7.2, true, 'manual_seed_v1'),
('Maruti Suzuki', 'e Vitara', 'Zeta+/Alpha+', 61.0, 56.1, 342, 'CCS2', 150.0, 11.0, true, 'manual_seed_v1')
;
