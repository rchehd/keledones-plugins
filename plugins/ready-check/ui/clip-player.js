const CONTAINERS = new Set([0x18538067, 0x1f43b675, 0x1654ae6b, 0xae, 0xa0]);
const CODEC = 0x86;
const CLUSTER_TIME = 0xe7;
const BLOCKS = new Set([0xa3, 0xa1]);
const CODECS = { V_VP8: "vp8", V_VP9: "vp09.00.10.08" };
const LAST_FRAME = 40_000;

// Reads the single video track of a Playwright WebM; timestamps are microseconds.
function readClip(bytes) {
  const frames = [];
  let position = 0;
  let cluster = 0;
  let codec;

  function number(keepMarker) {
    const first = bytes[position];
    const length = Math.clz32(first) - 23;
    if (length > 8) throw new Error("Unsupported recording");
    let value = keepMarker ? first : first & (0xff >> length);
    for (let index = 1; index < length; index += 1) value = value * 256 + bytes[position + index];
    position += length;
    return value;
  }

  while (position < bytes.length) {
    const id = number(true);
    const size = number(false);
    if (CONTAINERS.has(id)) continue;
    const content = bytes.subarray(position, position + size);

    if (id === CODEC) codec = CODECS[new TextDecoder().decode(content)];
    if (id === CLUSTER_TIME) cluster = content.reduce((total, byte) => total * 256 + byte, 0);

    if (BLOCKS.has(id)) {
      const offset = new DataView(content.buffer, content.byteOffset).getInt16(1);
      const type = !frames.length || (id === 0xa3 && content[3] & 0x80) ? "key" : "delta";
      frames.push({ type, timestamp: (cluster + offset) * 1000, data: content.subarray(4) });
    }

    position += size;
  }

  if (!codec || !frames.length) throw new Error("Unsupported recording");
  return { codec, frames };
}

// Stands in for <video> where the page's policy blocks every video URL, as in Claude's file pane.
export class ClipPlayer extends HTMLElement {
  paused = true;
  playbackRate = 1;
  time = 0;
  next = 0;

  load(bytes) {
    Object.assign(this, readClip(bytes));
    this.duration = (this.frames.at(-1).timestamp + LAST_FRAME) / 1e6;
    this.canvas = document.createElement("canvas");
    this.replaceChildren(this.canvas);

    return new Promise((resolve, reject) => {
      this.decoder = new VideoDecoder({ output: (frame) => { this.paint(frame); resolve(); }, error: reject });
      this.show();
    });
  }

  paint(frame) {
    if (frame.timestamp >= this.wanted) {
      this.canvas.width = frame.displayWidth;
      this.canvas.height = frame.displayHeight;
      this.canvas.getContext("2d").drawImage(frame, 0, 0);
    }

    frame.close();
  }

  get currentTime() {
    return this.time;
  }

  set currentTime(seconds) {
    this.time = Math.min(Math.max(seconds, 0), this.duration);
    this.show();
    this.dispatchEvent(new Event("timeupdate"));
  }

  show() {
    const index = Math.max(this.frames.findLastIndex((frame) => frame.timestamp <= this.time * 1e6), 0);

    if (index < this.next - 1 || !this.next) {
      this.decoder.reset();
      this.decoder.configure({ codec: this.codec, optimizeForLatency: true });
      this.next = this.frames.findLastIndex((frame, place) => place <= index && frame.type === "key");
    }

    this.wanted = this.frames[index].timestamp;
    while (this.next <= index) this.decoder.decode(new EncodedVideoChunk(this.frames[this.next++]));
  }

  async play() {
    if (!this.paused) return;
    if (this.time >= this.duration) this.currentTime = 0;
    this.paused = false;
    this.dispatchEvent(new Event("play"));
    let previous = performance.now();
    const tick = (now) => {
      if (this.paused) return;
      this.currentTime = this.time + Math.max(now - previous, 0) / 1000 * this.playbackRate;
      previous = now;

      if (this.time >= this.duration) this.pause();
      else requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  pause() {
    if (this.paused) return;
    this.paused = true;
    this.dispatchEvent(new Event("pause"));
  }
}

customElements.define("qa-clip", ClipPlayer);
