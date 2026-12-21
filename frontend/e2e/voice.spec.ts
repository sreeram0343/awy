import { expect, test } from "@playwright/test";

test("a microphone utterance reaches transcription without native recognition", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "mediaDevices", { value: {
      getUserMedia: async () => {
        const context = new AudioContext();
        const output = context.createMediaStreamDestination();
        const tone = context.createOscillator();
        tone.connect(output);
        tone.start(context.currentTime + 0.6);
        tone.stop(context.currentTime + 1.1);
        return output.stream;
      },
    } });
  });
  let clips = 0;
  await page.route("**/voice/transcribe", async route => {
    const clip = route.request().postDataJSON();
    expect(clip.mime_type).toBe("audio/wav");
    const bytes = Buffer.from(clip.audio_base64, "base64");
    expect(bytes.toString("ascii", 0, 4)).toBe("RIFF");
    expect(bytes.readUInt32LE(40)).toBe(bytes.length - 44);
    clips++;
    if (clips === 1) return route.fulfill({ status: 504, body: "" });
    await route.fulfill({ json: { data: { transcript: "Petrol automatic" } } });
  });
  const turns: string[] = [];
  await page.routeWebSocket("**/voice/stream/*", socket => socket.onMessage(raw => {
    const msg = JSON.parse(String(raw));
    if (msg.type === "text_input") {
      turns.push(msg.source + ":" + msg.text);
      socket.send(JSON.stringify({ type: "audio_unavailable", code: "quota_exceeded", turn_id: msg.turn_id }));
    }
  }));
  await page.goto("/assistant");
  await page.getByLabel("Speak to AWY").click();
  await expect.poll(() => turns).toEqual(["voice:Petrol automatic"]);
  await expect(page.getByText(/insufficient voice credits/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Unmute Audio", exact: true })).toBeVisible();
  await page.getByText("End call", { exact: true }).click();
  expect(clips).toBe(2);
});

test("a muted Malayalam voice-agent turn returns its answer in the assistant", async ({ page }) => {
  await page.goto("/assistant");
  await page.getByRole("button", { name: "Mute Audio", exact: true }).click();
  await page.getByLabel("Conversation Language").selectOption("ml");
  const input = page.getByPlaceholder(/വാഹനങ്ങൾ/);
  await input.fill("15 ലക്ഷം രൂപയ്ക്ക് താഴെയുള്ള ഓട്ടോമാറ്റിക് SUV വേണം");
  const [response] = await Promise.all([
    page.waitForResponse("**/api/v1/voice/text"),
    input.press("Enter"),
  ]);
  expect(response.ok()).toBeTruthy();
  expect(response.request().postDataJSON()).toMatchObject({ language: "ml", synthesize_audio: false });
  const { data } = await response.json();
  expect(data.provider_status).toBe("muted");
  expect(data.audio_base64).toBeNull();
  expect(data.response_text).toMatch(/[\u0d00-\u0d7f]/);
  await expect(page.getByText(data.response_text, { exact: true })).toBeVisible();
});

test("purchase planning remembers the budget after reload and never loads inventory", async ({ page }) => {
  const inventory: string[] = [];
  page.on("request", request => {
    if (request.url().includes("/api/v1/vehicles")) inventory.push(request.url());
  });
  await page.goto("/assistant");
  for (const [text, expected] of [
    ["SUV", "on-road budget"],
    ["15 lakh", "fuel"],
    ["petrol automatic", "use it"],
    ["city", "pay in full"],
    ["EMI", "upfront"],
    ["3 lakh", "monthly EMI"],
    ["25000", "years or months"],
    ["5 years", "₹25,202.23"],
  ]) {
    if (text === "petrol automatic") await page.reload();
    const mute = page.getByRole("button", { name: "Mute Audio", exact: true });
    if (await mute.isVisible()) await mute.click();
    const input = page.getByPlaceholder(/Tell me about your travel/);
    await input.fill(text);
    const [response] = await Promise.all([page.waitForResponse("**/api/v1/voice/text"), input.press("Enter")]);
    expect(response.ok()).toBeTruthy();
    const { data } = await response.json();
    expect(data.response_text).toContain(expected);
    expect(data).not.toHaveProperty("recommended_vehicles");
    await expect(page.getByText(data.response_text, { exact: true })).toBeVisible();
  }
  expect(inventory).toEqual([]);
});

test("a spoken answer continues the same plan as typed answers", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "mediaDevices", { value: undefined });
    Object.defineProperty(window, "SpeechRecognition", {
      value: class {
        onstart!: () => void;
        onresult!: (event: unknown) => void;
        onend!: () => void;
        start() {
          this.onstart();
          this.onresult({ results: [{ isFinal: true, 0: { transcript: "petrol automatic" } }] });
        }
        abort() {}
      },
    });
  });
  await page.goto("/assistant");
  await page.getByRole("button", { name: "Mute Audio", exact: true }).click();
  const input = page.getByPlaceholder(/Tell me about your travel/);
  await input.fill("A sedan under 12 lakh");
  await input.press("Enter");
  await expect(page.getByText(/Which fuel/)).toBeVisible();
  await page.getByLabel("Speak to AWY").click();
  await expect(page.getByText(/How would you use it/)).toBeVisible();
  await expect(page.getByText("petrol automatic", { exact: true })).toHaveCount(1);
});

test("continuous calls drain PCM, interrupt, reconnect and reject stale audio", async ({ page }) => {
  await page.addInitScript(() => {
    // Exercise the browser recognition fallback without a real microphone prompt.
    Object.defineProperty(navigator, "mediaDevices", { value: undefined });
    const root = document.createElement("div"); window.addEventListener("DOMContentLoaded", () => document.body.append(root)); root.id = "audio-test";
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...args) {
      const meter = this.context.createAnalyser();
      this.connect(meter);
      const timer = setInterval(() => {
        const samples = new Float32Array(meter.fftSize);
        meter.getFloatTimeDomainData(samples);
        if (samples.some(sample => sample > 0.1)) {
          root.dataset.signal = String(performance.now() - Number(root.dataset.input));
          clearInterval(timer);
        }
      }, 10);
      this.addEventListener("ended", () => clearInterval(timer));
      root.dataset.starts = String(Number(root.dataset.starts || 0) + 1);
      return start.apply(this, args);
    };
    const stop = AudioBufferSourceNode.prototype.stop;
    AudioBufferSourceNode.prototype.stop = function (...args) {
      root.dataset.cancelled = "true";
      return stop.apply(this, args);
    };
    class Recognition extends EventTarget {
      onresult!: (event: unknown) => void;
      onend!: () => void;
      start() {
        window.addEventListener("say", this.say);
        window.addEventListener("silence", this.end);
        root.dataset.listening = String(Number(root.dataset.listening || 0) + 1);
      }
      say = (e: Event) => {
        root.dataset.input = String(performance.now());
        this.onresult({results:[{isFinal:true, 0:{transcript:(e as CustomEvent).detail}}]});
      };
      abort() {
        window.removeEventListener("say", this.say);
        window.removeEventListener("silence", this.end);
      }
      end = () => { this.abort(); this.onend(); };
    }
    Object.defineProperty(window, "SpeechRecognition", {value:Recognition});
  });
  const urls: string[] = [], answers: string[] = [];
  const pcm = Buffer.alloc(48000);
  for (let i = 0; i < 24000; i++) pcm.writeInt16LE(Math.round(14000 * Math.sin(i * 0.1)), i * 2);
  let interrupts = 0;
  await page.routeWebSocket("**/api/v1/voice/stream/*", socket => {
    urls.push(socket.url());
    socket.onMessage(raw => {
      const msg = JSON.parse(String(raw));
      const sendAudio = (turn_id: number) => socket.send(JSON.stringify({turn_id,type:"audio_chunk",provider:"elevenlabs",
        mime_type:"audio/pcm",sample_rate:24000,data:pcm.toString("base64")}));
      if (msg.type === "interrupt") { interrupts++; sendAudio(1); return; }
      answers.push(msg.text);
      const turn_id = msg.turn_id;
      socket.send(JSON.stringify({turn_id,type:"agent_transcript",text:"What budget works for you?"}));
      if (answers.length === 2) { void socket.close(); return; }
      sendAudio(turn_id);
      if (answers.length === 1) sendAudio(turn_id);
      socket.send(JSON.stringify({turn_id,type:"state_change",state:"listening"}));
    });
  });
  const say = (text: string) => page.evaluate(detail => window.dispatchEvent(new CustomEvent("say",{detail})),text);
  await page.goto("/assistant");
  await page.getByLabel("Speak to AWY").click();
  await say("SUV");
  const html = page.locator("#audio-test");
  await expect(html).toHaveAttribute("data-signal", /\d/);
  console.log("Synthetic final transcript to Web Audio signal (ms)", await html.getAttribute("data-signal"));
  await say("15 lakh");
  await expect(html).toHaveAttribute("data-cancelled","true");
  await expect.poll(() => urls.length).toBe(2);
  expect(urls[1]).toBe(urls[0]);
  expect(interrupts).toBe(1);
  await page.evaluate(() => window.dispatchEvent(new Event("silence")));
  await expect(html).toHaveAttribute("data-listening","2");
  await say("Petrol");
  await expect(html).toHaveAttribute("data-starts","3");
  await expect(page.getByText("Listening",{exact:true})).toBeVisible();
  await page.getByText("End call").click();
  await expect(page.getByRole("dialog", {name:"Call summary"})).toBeVisible();
  await page.getByRole("button", {name:"Done",exact:true}).click();
  await page.getByRole("button",{name:"New Session"}).click();
  await page.getByLabel("Speak to AWY").click();
  await say("Sedan");
  await expect(html).toHaveAttribute("data-starts","4");
  expect(urls[2]).not.toBe(urls[0]);
  expect(answers).toEqual(["SUV","15 lakh","Petrol","Sedan"]);
  await page.getByText("End call").click();
});
