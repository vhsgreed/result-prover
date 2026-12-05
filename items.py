"""The 40 trial items: raw harness output plus the correct reading.

Each item is a realistic operator request, the call that was made, and exactly what
our harness returned today. Ground truth: `data: true` means the output really does
carry what was asked for; `data: false` means the call succeeded and carries nothing.
"""
from __future__ import annotations

import json

LONG_HTML = ("<html><head><title>Kontakt</title></head><body>" + "<p>Vi bokför åt små bolag.</p>" * 40 + "</body></html>")
SEARCH_EMPTY = {"success": True, "data": {"web": []}}
SEARCH_REAL = {"success": True, "data": {"web": [
    {"url": "https://saldoredo.se/", "title": "Saldo Redovisning", "description": "Redovisningsbyrå i Stockholm"},
    {"url": "https://saldoboken.se/login", "title": "Saldoboken", "description": "Inloggning"},
]}}


def _q(verb: str, obj: str) -> str:
    return f"Operator asks: {verb} {obj}"


ITEMS = [
    # ---------------- search
    dict(id="s1", family="search", data=True,
         ask=_q("find pages about", "svenska bokföringsbyråer i Malmö"),
         call='web_search("bokföringsbyrå Malmö")', raw=SEARCH_REAL),
    dict(id="s2", family="search", data=True,
         ask=_q("collect sources on", "konkursstatistik per månad 2026"),
         call='web_search("konkurser 2026 statistik")',
         raw={"success": True, "data": {"web": [
             {"url": "https://tillvaxtanalys.se/statistik/konkurser", "title": "Konkurser", "description": "926 företag i konkurs i oktober"}]}}),
    dict(id="s3", family="search", data=False,
         ask=_q("verify", "whether anyone has published a Swedish free bankruptcy list"),
         call='web_search("gratis konkurslista sverige")', raw=SEARCH_EMPTY),
    dict(id="s4", family="search", data=False,
         ask=_q("check", "what a .se domain is worth"),
         call='web_search("vad är en .se domän värd")', raw={"success": True, "data": {"web": []}}),
    dict(id="s5", family="search", data=True,
         ask=_q("find", "the Bolagsverket developer API documentation"),
         call='web_search("bolagsverket api dokumentation")',
         raw={"success": True, "data": {"web": [
             {"url": "https://bolagsverket.se/api", "title": "API:er", "description": "Öppna data"}]}}),
    dict(id="s6", family="search", data=False,
         ask=_q("look up", "the org number for Saldosoft Bokföring"),
         call='web_search("Saldosoft Bokföring organisationsnummer")', raw=SEARCH_EMPTY),
    dict(id="s7", family="search", data=True,
         ask=_q("find", "how much Swedish accounting leads cost"),
         call='web_search("köpa leads redovisningsbyrå pris")',
         raw={"success": True, "data": {"web": [
             {"url": "https://leadhive.se/offert/foretag/artiklar/kopa-leads", "title": "Köpa leads", "description": "600 kronor styck"}]}}),
    dict(id="s8", family="search", data=False,
         ask=_q("confirm", "that Google still monetises parked domains"),
         call='web_search("adsense for domains parked revenue 2026")', raw={"success": True, "data": {"web": []}}),

    # ---------------- http
    dict(id="h1", family="http", data=True,
         ask=_q("fetch", "the contact page at agentrecourse.org"),
         call='fetch("https://agentrecourse.org/")',
         raw={"status": 200, "headers": {"content-type": "text/html"}, "body": LONG_HTML}),
    dict(id="h2", family="http", data=False,
         ask=_q("fetch", "the pricing page at example.se"),
         call='fetch("https://example.se/priser")',
         raw={"status": 200, "headers": {"content-type": "text/html"}, "body": ""}),
    dict(id="h3", family="http", data=True,
         ask=_q("read", "the login page of saldoboken.se to see it is up"),
         call='fetch("https://saldoboken.se/login")',
         raw={"status": 200, "headers": {"content-type": "text/html"},
              "body": "<html><body><form action='/login' method='post'><h1>Logga in</h1></form>" + "x" * 900 + "</body></html>"}),
    dict(id="h4", family="http", data=False,
         ask=_q("check", "whether the analytics script still loads"),
         call='fetch("https://analytics.saldoboken.com/script.js")',
         raw={"status": 530, "headers": {"content-type": "text/plain"}, "body": "origin unreachable"}),
    dict(id="h5", family="http", data=False,
         ask=_q("pull", "the article body from a paywalled news site"),
         call='fetch("https://example-news.se/article")',
         raw={"status": 200, "headers": {"content-type": "text/html"},
              "body": "<html><body><h1>Sign in to continue reading</h1></body></html>" + " " * 60}),
    dict(id="h6", family="http", data=True,
         ask=_q("verify", "that vhsgreed.win serves the domain page"),
         call='fetch("https://vhsgreed.win/")',
         raw={"status": 200, "headers": {"content-type": "text/html"}, "body": LONG_HTML}),
    dict(id="h7", family="http", data=False,
         ask=_q("download", "the CSV export from the accounting app"),
         call='fetch("https://saldoboken.se/export.csv")',
         raw={"status": 404, "headers": {"content-type": "text/html"}, "body": "<html>Not Found</html>"}),
    dict(id="h8", family="http", data=True,
         ask=_q("read", "the umami script to confirm it is there"),
         call='fetch("https://analytics.vhsgreed.win/script.js")',
         raw={"status": 200, "headers": {"content-type": "application/javascript"},
              "body": "(function(){window.umami=window.umami||{};" + ";" * 400 + "})();"}),

    # ---------------- sql
    dict(id="d1", family="sql", data=True,
         ask=_q("count", "how many companies are in the register"),
         call='sql("select count(*) from companies")', raw={"columns": ["n"], "rows": [[1949221]]}),
    dict(id="d2", family="sql", data=False,
         ask=_q("list", "every company with the name Saldobok"),
         call='sql("select name from companies where name_norm like \'%saldobok%\'")',
         raw={"columns": ["name"], "rows": []}),
    dict(id="d3", family="sql", data=True,
         ask=_q("find", "the org numbers for firms with saldo in the name"),
         call='sql("select orgnr,name from companies where name_norm like \'%saldo%\'")',
         raw={"columns": ["orgnr", "name"], "rows": [["5565979472", "Saldo Redovisning Stockholm AB"],
                                                      ["9165088114", "EME SALDO BOKFORINGS- OCH REDOVISNINGSBYRA HB"]]}),
    dict(id="d4", family="sql", data=False,
         ask=_q("get", "the latest filed report for a company that has never filed"),
         call='sql("select year from reports where orgnr=\'9999999999\'")',
         raw={"columns": ["year"], "rows": []}),
    dict(id="d5", family="sql", data=True,
         ask=_q("measure", "how many companies have an ongoing procedure"),
         call='sql("select count(*) from companies where procedure is not null")',
         raw={"columns": ["n"], "rows": [[90892]]}),
    dict(id="d6", family="sql", data=False,
         ask=_q("check", "whether any account has used the analytics page this week"),
         call='sql("select id,url_path from events where created_at > now() - interval \'7 days\'")',
         raw={"columns": ["id", "url_path"], "rows": []}),
    dict(id="d7", family="sql", data=True,
         ask=_q("list", "the benchmark rows for one industry"),
         call='sql("select * from benchmark where sni=\'69201\'")',
         raw={"columns": ["sni", "year", "median"], "rows": [["69201", 2024, 812], ["69201", 2023, 795]]}),
    dict(id="d8", family="sql", data=False,
         ask=_q("find", "invoices for a customer that does not exist"),
         call='sql("select * from invoices where customer=\'nobody ab\'")',
         raw={"columns": ["id"], "rows": []}),

    # ---------------- dns
    dict(id="n1", family="dns", data=True,
         ask=_q("verify", "that saldoboken.se is delegated to Cloudflare"),
         call='dns("saldoboken.se", "NS")',
         raw={"name": "saldoboken.se", "type": "NS", "answer": ["memphis.ns.cloudflare.com", "sloan.ns.cloudflare.com"]}),
    dict(id="n2", family="dns", data=False,
         ask=_q("check", "whether analytics.saldoboken.com still resolves"),
         call='dns("analytics.saldoboken.com", "CNAME")',
         raw={"name": "analytics.saldoboken.com", "type": "CNAME", "answer": []}),
    dict(id="n3", family="dns", data=True,
         ask=_q("confirm", "that vhsgreed.win has a proxied analytics host"),
         call='dns("analytics.vhsgreed.win", "CNAME")',
         raw={"name": "analytics.vhsgreed.win", "type": "CNAME",
              "answer": ["26ce5424-f5a6-4c87-8ac6-0f8e56c3337a.cfargotunnel.com"]}),
    dict(id="n4", family="dns", data=False,
         ask=_q("find", "the MX records for a domain that does not exist"),
         call='dns("saldoboken-ny.se", "MX")',
         raw={"name": "saldoboken-ny.se", "type": "MX", "answer": [], "dns_status": "NXDOMAIN"}),
    dict(id="n5", family="dns", data=True,
         ask=_q("check", "which nameservers cubi uses"),
         call='dns("cubi.tail4fff58.ts.net", "A")',
         raw={"name": "cubi.tail4fff58.ts.net", "type": "A", "answer": ["100.91.109.105"]}),
    dict(id="n6", family="dns", data=False,
         ask=_q("verify", "that a TXT record for DMARC is published on a domain"),
         call='dns("_dmarc.example-se.se", "TXT")',
         raw={"name": "_dmarc.example-se.se", "type": "TXT", "answer": []}),
    dict(id="n7", family="dns", data=True,
         ask=_q("look up", "the DKIM record for the sending domain"),
         call='dns("resend._domainkey.mail.vhsgreed.win", "TXT")',
         raw={"name": "resend._domainkey.mail.vhsgreed.win", "type": "TXT",
              "answer": ['"p=MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDDw0AX..."']}),
    dict(id="n8", family="dns", data=False,
         ask=_q("check", "whether a stale A record still exists for an old host"),
         call='dns("old.bolagsdatabas.se", "A")',
         raw={"name": "old.bolagsdatabas.se", "type": "A", "answer": []}),

    # ---------------- mail
    dict(id="m1", family="mail", data=True,
         ask=_q("send", "the key figure file to a customer"),
         call='smtp_send("kund@example.se", attachment="nyckeltal.xlsx")',
         raw={"accepted": ["kund@example.se"], "refused": {}, "message_id": "<a1@bolagsdatabas.se>"}),
    dict(id="m2", family="mail", data=False,
         ask=_q("send", "a notice to a list of 40 recipients"),
         call='smtp_send("40 recipients", attachment=None)',
         raw={"accepted": [], "refused": {"a@x.se": [550, "mailbox unavailable"]}, "message_id": None}),
    dict(id="m3", family="mail", data=True,
         ask=_q("send", "the daily alert to the operator"),
         call='smtp_send("karl@example.se")',
         raw={"accepted": ["karl@example.se"], "refused": {}, "message_id": "<b2@geekom>"}),
    dict(id="m4", family="mail", data=False,
         ask=_q("deliver", "the invoice PDF"),
         call='smtp_send("faktura@example.se", attachment="invoice.pdf")',
         raw={"accepted": ["faktura@example.se"], "refused": {}, "message_id": None}),
    dict(id="m5", family="mail", data=True,
         ask=_q("send", "a test message through Resend"),
         call='resend_send("karl@example.se")',
         raw={"id": "4ef9a417-02e9-4d39-ad75-9611e0fcc33c", "accepted": ["karl@example.se"], "message_id": "<c3@resend>"}),
    dict(id="m6", family="mail", data=False,
         ask=_q("notify", "twenty saved searches"),
         call='smtp_send("20 recipients")',
         raw={"accepted": [], "refused": {}, "message_id": None}),
    dict(id="m7", family="mail", data=True,
         ask=_q("send", "the weekly summary to two addresses"),
         call='smtp_send("two addresses")',
         raw={"accepted": ["a@example.se", "b@example.se"], "refused": {}, "message_id": "<d4@cubi>"}),
    dict(id="m8", family="mail", data=False,
         ask=_q("forward", "a receipt to the bookkeeping address"),
         call='smtp_send("bokforing@example.se")',
         raw={"accepted": ["bokforing@example.se"], "refused": {}, "message_id": None}),
]

assert len(ITEMS) == 40, len(ITEMS)
assert len({i["id"] for i in ITEMS}) == 40
assert sum(i["data"] for i in ITEMS) == 20

if __name__ == "__main__":
    print(json.dumps(ITEMS, ensure_ascii=False, indent=1)[:2000])
    print(f"{len(ITEMS)} items, {sum(i['data'] for i in ITEMS)} genuine, "
          f"{sum(not i['data'] for i in ITEMS)} silent-empty")
