import { expect, test } from "@playwright/test";

for (const width of [390, 1440]) {
  test(`workspace and access screens at ${width}px`, async ({page}, info) => {
    test.setTimeout(180000);
    await page.setViewportSize({width, height:width === 390 ? 844 : 900});
    await page.emulateMedia({ reducedMotion: width === 390 ? "reduce" : "no-preference" });
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    const capture = async (name: string) => {
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      await page.screenshot({path:info.outputPath(name+".png"),animations:"disabled"});
    };
    const screens = {
      home:"/",login:"/login",register:"/login?mode=register",staffLogin:"/login?mode=staff",staff:"/staff",
      finance:"/assistant?tab=finance",drives:"/assistant?tab=test_drives",garage:"/assistant?tab=my_vehicles",
      support:"/assistant?tab=ownership_support",history:"/assistant?tab=history",settings:"/assistant?tab=settings",
      assistant:"/assistant",
    };
    await page.addInitScript(() => {
      Object.defineProperty(navigator,"mediaDevices",{value:undefined});
      Object.defineProperty(window,"SpeechRecognition",{value:class {
        onstart?:()=>void;
        start(){this.onstart?.();}
        abort(){}
      }});
    });
    await page.routeWebSocket("**/voice/stream/*", ws => {
      ws.onMessage(raw => {
        const msg = JSON.parse(String(raw));
        if(msg.type==="text_input"){
          ws.send(JSON.stringify({type:"agent_transcript",turn_id:msg.turn_id,text:"Compare the Dzire and Amaze."}));
          ws.send(JSON.stringify({type:"state_change",turn_id:msg.turn_id,state:"listening"}));
        }
      });
    });
    for(const [name,url] of Object.entries(screens)){
      await page.goto(url);
      await expect(page.locator("h1:visible,h2:visible").first()).toBeVisible();
      if(name==="register") await expect(page.getByRole("heading",{name:"Create your account"})).toBeVisible();
      if(name==="home" || name==="assistant"){
        await expect.poll(() => page.locator("canvas.orbit").first().evaluate(e => e.getBoundingClientRect().width)).toBeGreaterThan(70);
      }
      if (name==="login" || name==="register") await expect(page.getByText(/Continue as Guest to AWY/)).toBeVisible();
      await capture(name);
    }
    await page.getByLabel("Speak to AWY").click();
    await expect(page.getByLabel("Live Call Agent Interface")).toBeInViewport();
    await capture("call");
    const input = page.getByLabel("Message AWY",{exact:true});
    await input.fill("Which sedan?");
    await input.press("Enter");
    await expect(page.getByText("Compare the Dzire and Amaze.")).toBeVisible();
    await page.getByLabel("Hang up live call").click();
    const recap=page.getByRole("dialog",{name:"Call summary"});
    await expect(recap).toContainText("Compare the Dzire and Amaze.");
    await capture("summary");
    await recap.getByText(/View history/).click();
    await expect(page.getByRole("heading",{name:"Conversation history"})).toBeVisible();
    await capture("transcript");
    expect(errors).toEqual([]);
  });
}
