import { icon } from "./icons.js";

const SPEEDS = [0.5, 1, 1.5, 2];

function control(name, label, action) {
  const item = document.createElement("button");
  item.type = "button";
  item.title = label;
  item.setAttribute("aria-label", label);
  item.append(icon(name));
  item.addEventListener("click", action);
  return item;
}

function clock(seconds) {
  const total = Number.isFinite(seconds) ? Math.floor(seconds) : 0;
  return Math.floor(total / 60) + ":" + String(total % 60).padStart(2, "0");
}

function moreMenu(media, words, download) {
  const menu = document.createElement("div");
  menu.className = "qa-player-menu";
  menu.hidden = true;
  const speeds = document.createElement("div");
  speeds.setAttribute("role", "group");
  speeds.setAttribute("aria-label", words.speed);
  const caption = document.createElement("span");
  caption.textContent = words.speed;
  speeds.append(caption);

  for (const speed of SPEEDS) {
    const option = document.createElement("button");
    option.type = "button";
    option.textContent = speed + "×";
    option.setAttribute("aria-pressed", String(speed === 1));
    option.addEventListener("click", () => {
      media.playbackRate = speed;
      for (const other of speeds.querySelectorAll("button")) other.setAttribute("aria-pressed", String(other === option));
    });
    speeds.append(option);
  }

  menu.append(speeds, download);
  return menu;
}

// The widget and the saved report share these controls, so a recording looks the same in both.
export function playerControls(media, words, download) {
  const bar = document.createElement("div");
  bar.className = "qa-player-bar";
  const switchPlay = () => (media.paused ? media.play()?.catch(() => {}) : media.pause());
  const toggle = control("play", words.play, switchPlay);
  const time = document.createElement("span");
  const slider = document.createElement("input");
  Object.assign(slider, { type: "range", min: 0, max: 1, step: 0.001, value: 0 });
  slider.setAttribute("aria-label", words.position);
  slider.addEventListener("input", () => { media.currentTime = slider.value * media.duration; });
  const menu = moreMenu(media, words, download);
  const more = control("more", words.more, () => showMenu(menu.hidden));

  function showMenu(open) {
    menu.hidden = !open;
    more.setAttribute("aria-expanded", String(open));
  }

  function showTime() {
    const share = media.duration ? Math.min(media.currentTime / media.duration, 1) : 0;
    slider.value = share;
    slider.style.setProperty("--played", share * 100 + "%");
    time.textContent = clock(media.currentTime) + " / " + clock(media.duration);
    slider.setAttribute("aria-valuetext", time.textContent);
  }

  function follow() {
    showTime();
    if (!media.paused) requestAnimationFrame(follow);
  }

  function showState() {
    const label = media.paused ? words.play : words.pause;
    toggle.replaceChildren(icon(media.paused ? "play" : "pause"));
    toggle.title = label;
    toggle.setAttribute("aria-label", label);
    bar.classList.toggle("is-playing", !media.paused);
    follow();
  }

  media.addEventListener("click", switchPlay);
  for (const name of ["play", "pause"]) media.addEventListener(name, showState);
  for (const name of ["loadedmetadata", "timeupdate", "seeked"]) media.addEventListener(name, showTime);
  bar.addEventListener("focusout", ({ relatedTarget }) => {
    if (!bar.contains(relatedTarget)) showMenu(false);
  });
  bar.append(toggle, time, more, slider, menu);
  showMenu(false);
  showState();
  return bar;
}
