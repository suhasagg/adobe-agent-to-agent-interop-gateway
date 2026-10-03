from app.policy import PolicyEngine
def test_read(): assert PolicyEngine().evaluate("a","b","s","READ","STANDARD").allow
def test_block(): assert not PolicyEngine().evaluate("a","b","s","READ","BLOCKED").allow
def test_write_approval(): assert PolicyEngine().evaluate("a","b","s","WRITE","STANDARD").approval
