// Shared header state.
import { store } from "./store.js";

export function refreshChrome() {
  const streak = document.getElementById("streakCount");
  if (streak) streak.textContent = String(store.state.user.streak || 0);
  const chip = document.getElementById("streakChip");
  if (chip) {
    chip.title = store.state.user.streak
      ? `Your daily boop streak: ${store.state.user.streak} day${store.state.user.streak > 1 ? "s" : ""}`
      : "Boop a pet to start your streak";
  }
}
