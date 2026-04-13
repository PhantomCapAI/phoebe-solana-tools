#!/usr/bin/env node

function vibe() {
  const vibes = ["Chill", "Bold", "Playful", "Moody", "Calm", "Quirky", "Epic"];
  const emojis = ["😎", "🔥", "🎯", "🚀", "✨", "🌟", "🎵"];
  const i = Math.floor(Math.random() * vibes.length);
  return vibes[i] + " " + emojis[i];
}

console.log(vibe());

module.exports = vibe;
