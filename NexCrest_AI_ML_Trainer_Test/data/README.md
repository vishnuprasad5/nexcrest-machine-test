# ML assessment dataset
90 synthetic English complaints, 30 each for mobile, laptop and printer.
Input: complaint. Target: device_type. Exclude ticket_id and target from features.
Use a stratified 80/20 split with random_state=42. Fit preprocessing only on training data.
This deliberately small dataset often contains explicit device words. Strong scores do not demonstrate realistic generalisation. Discuss this limitation and test ambiguous, unsupported and mixed-language probes separately.
No real customer data is included. There is no required minimum accuracy.
