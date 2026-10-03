from app.security import digest
def test_digest_is_canonical(): assert digest({"a":1,"b":2})==digest({"b":2,"a":1})
