from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:8766"
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",headless=True)
    page=browser.new_page(viewport={"width":1280,"height":900})
    page.set_default_timeout(5500)
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    assert page.request.post(BASE+"/api/connections/check",data={}).status==403
    page.goto(BASE)
    page.locator("#setup").click()
    d=page.locator("#connect-dialog")
    assert d.evaluate("(x)=>x.open"), (errors,page.locator("#setup").count())
    d.get_by_text("三路连接检查",exact=True).click()
    with page.expect_response("**/api/connections/check",timeout=12000) as response:
        d.get_by_role("button",name="检查连接",exact=True).click()
    data=response.value.json()
    assert [x["name"] for x in data["sources"]]==["美客多","1688","南鲸信息网"],data
    assert data["sources"][2]["data"]=="import_only"
    expect(d.get_by_text("检查时间：",exact=False)).to_be_visible()
    expect(d.get_by_text("尚未确认官方入口",exact=False)).to_be_visible()
    assert not errors,errors
    print(data)
    browser.close()
