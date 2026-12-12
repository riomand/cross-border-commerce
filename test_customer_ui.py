from playwright.sync_api import sync_playwright,expect
origin="http://127.0.0.1:8766"
with sync_playwright() as p:
 b=p.chromium.launch(executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",headless=True)
 c=b.new_context(viewport={"width":1280,"height":900})
 page=c.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
 page.goto(origin+"/")
 expect(page.get_by_role("link",name="打开客户展示页 ↗")).to_be_visible()
 page.goto(origin+"/customer.html")
 expect(page.locator("#shown")).to_have_text("30")
 assert page.locator(".item:visible").count()==10
 page.locator("#cnext").click()
 expect(page.locator("#cpage")).to_have_text("第 2 / 3 页")
 assert page.locator(".item:visible").count()==10
 page.locator("#cprev").click()
 assert page.locator('input[type=password]').count()==0
 assert page.locator(".spec-icon").count()==30
 assert "img-src 'none'" in page.locator("meta[http-equiv=Content-Security-Policy]").get_attribute("content")
 page.locator('[data-filter="旅行收纳"]').click()
 expect(page.locator("#shown")).to_have_text("7")
 page.locator(".item:visible summary").first.click()
 expect(page.locator(".item[open] .item-details")).to_be_visible()
 expect(page.locator("#customer-inspect")).to_be_visible()
 page.locator("#next-stage").click()
 expect(page.locator("#demo-status")).to_contain_text("市场量证已核对（模拟）")
 page.locator("#close-right").click()
 expect(page.locator(".item[open] .cost-grid")).to_contain_text("跨境履约")
 page.locator("#pressure").click()
 expect(page.locator(".item:visible .stress").first).to_be_visible()
 page.locator("#only").click()
 expect(page.locator("#shown")).to_have_text("0")
 expect(page.locator("#empty")).to_be_visible()
 page.locator("#only").click()
 page.locator('[data-filter="全部"]').click()
 page.locator("#search").fill("133 件")
 expect(page.locator("#shown")).to_have_text("1")
 page.locator("#search").fill("")
 page.screenshot(path="/tmp/meli-customer-preview.png")
 page.set_viewport_size({"width":390,"height":844})
 assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
 page.emulate_media(reduced_motion="reduce")
 assert page.locator("body").evaluate("(x)=>getComputedStyle(x,'::before').animationName")=="none"
 assert not errors,errors
 b.close()
print("客户展示版：30 个样本、筛选、压力切换、成本明细、无凭证控件、390px 窄屏与减少动态效果均通过。")
