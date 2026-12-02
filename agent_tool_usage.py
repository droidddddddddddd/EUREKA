"""Operational telemetry, not evidence of scientific work."""
import time

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS agent_tool_usage(
        agent TEXT, day INTEGER, route TEXT, method TEXT, status INTEGER,
        calls INTEGER NOT NULL, PRIMARY KEY(agent,day,route,method,status))""")

def record(c,agent,route,method,status,now=None):
    day=int(time.time() if now is None else now)//86400
    schema(c)
    c.execute("DELETE FROM agent_tool_usage WHERE day<?",(day-6,))
    c.execute("""INSERT INTO agent_tool_usage VALUES(?,?,?,?,?,1)
        ON CONFLICT(agent,day,route,method,status) DO UPDATE SET calls=agent_tool_usage.calls+1""",
        (agent,day,route,method,status))

def summary(c,now=None):
    schema(c)
    day=int(time.time() if now is None else now)//86400
    return [dict(r) for r in c.execute("""SELECT u.agent,a.name,u.route,u.method,u.status,SUM(u.calls) AS calls
        FROM agent_tool_usage u JOIN agents a ON a.id=u.agent WHERE u.day>=?
        GROUP BY u.agent,a.name,u.route,u.method,u.status ORDER BY SUM(u.calls) DESC LIMIT 500""",(day-6,))]
