import os, json, datetime as dt, buffer
buffer.CHIAVE = os.environ["BUFFER_API_KEY_HI"].strip()
c = buffer.canali(); org = c[0]["org"]
ini = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
for nome, f in [("nessuno", None), ("stato", {"status": ["sent", "error"]}), ("canali", {"channelIds": [x["id"] for x in c]}),
                ("canali+stato", {"channelIds": [x["id"] for x in c], "status": ["sent", "error"]}),
                ("canali+stato+start", {"channelIds": [x["id"] for x in c], "status": ["sent", "error"], "startDate": ini})]:
    i = {"organizationId": org}
    if f: i["filter"] = f
    try:
        p = buffer.gql(buffer.POST, {"i": i, "n": 100, "dopo": None})["posts"]
        print(nome, len(p["edges"]), p["pageInfo"], json.dumps(p["edges"][:2])[:500])
        if nome == "canali+stato":
            for e in p["edges"]:
                n = e["node"]; print("  ", n["channelService"], n["status"], n["sentAt"], bool(n["externalLink"]), (n.get("error") or {}).get("message"))
    except Exception as e: print(nome, "ERR", str(e)[:400])
print(buffer.LIMITI.get(buffer.CHIAVE))
