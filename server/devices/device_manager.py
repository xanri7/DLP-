from server.database.connection import db
from server.validators import text
STATUSES={"PENDING","ONLINE","OFFLINE","DISABLED"}
def add_device(device_id,hostname,platform,status="PENDING",db_path=None):
    for v,k in ((device_id,"device_id"),(hostname,"hostname"),(platform,"platform")): text(v,k,120)
    if status not in STATUSES: raise ValueError("Invalid status")
    with db(db_path,True) as c: c.execute("INSERT INTO devices(device_id,hostname,platform,status) VALUES(?,?,?,?)",(device_id,hostname,platform,status))
    return device_id
def list_devices(db_path=None):
    with db(db_path) as c: rows=c.execute("SELECT * FROM devices ORDER BY registered_at DESC").fetchall()
    return [dict(r) for r in rows]

def update_device(device_id,db_path=None,hostname=None,platform=None,status=None):
    fields=[]
    values=[]
    if hostname is not None:
        fields.append("hostname=?"); values.append(text(hostname,"hostname",120))
    if platform is not None:
        fields.append("platform=?"); values.append(text(platform,"platform",120))
    if status is not None:
        if status not in STATUSES: raise ValueError("Invalid status")
        fields.append("status=?"); values.append(status)
    if not fields: raise ValueError("No device fields supplied")
    values.append(device_id)
    with db(db_path,True) as c:
        cur=c.execute("UPDATE devices SET "+", ".join(fields)+" WHERE device_id=?",values)
        if cur.rowcount!=1: raise ValueError("Device not found")
    return device_id
