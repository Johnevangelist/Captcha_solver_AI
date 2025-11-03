class Config:
    DEMO_BASE = "http://127.0.0.1:5000"
    TARGET_URL = DEMO_BASE + "/en/register/business-info"
    SUCCESS_REDIRECT = DEMO_BASE + "/en/register/verification-new-register"
    API_CHECK = DEMO_BASE + "/api/check_email"
    API_VERIFY = DEMO_BASE + "/api/verify"
    MODE = "DEMO"
    RATE_LIMIT = {
        "calls": 2,
        "period_seconds": 15
    }
    FILES = {
        "emails": "data/emails.txt",
        "valid": "data/valid.txt",
        "debug_dir": "debug_responses"
    }
    CAPTCHA = {
        "puzzle_tolerance": 8
    }
