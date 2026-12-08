"""Compact, mobile-first presentation for the meal diary."""

from datetime import datetime, timedelta
from html import escape

import streamlit as st

from health_ui import energy_ledger, sync_button
from i18n import tr, food_name
from meals import SG_TIME, coverage_status, delete_meal, load_foods, meal_thumbnail, recent_activity, total_nutrients
from meal_targets import daily_hint, meal_target
from planning import THEMES, span


def apply_mobile_style():
    st.html("""
    <style>
      :root {
        --meal-ink: light-dark(#141922, #EEF3FA);
        --dock-ink: light-dark(#424D5E, #CBD6E6);
        --glass-stage: light-dark(#E8EDF5, #0D121B);
        --glass-trough: light-dark(linear-gradient(180deg, rgba(219,227,240,.86) 0%, rgba(232,238,247,.78) 100%),
                                   linear-gradient(180deg, rgba(16,23,35,.88) 0%, rgba(24,33,48,.82) 100%));
        --glass-rail: light-dark(linear-gradient(180deg, rgba(226,233,244,.86) 0%, rgba(240,244,251,.82) 100%),
                                 linear-gradient(180deg, rgba(20,28,41,.88) 0%, rgba(29,39,55,.84) 100%));
        --rail-edge: light-dark(rgba(15,23,42,.11), rgba(190,212,244,.24));
        --glass-glint: light-dark(rgba(255,255,255,1), rgba(220,235,255,.36));
        --glass-refract-cool: light-dark(rgba(96,166,255,.28), rgba(104,174,255,.26));
        --glass-refract-warm: light-dark(rgba(255,168,118,.24), rgba(255,166,114,.18));
        --meal-card: light-dark(linear-gradient(168deg, rgba(255,255,255,.94) 0%, rgba(247,250,254,.84) 100%),
                                linear-gradient(168deg, rgba(31,42,58,.90) 0%, rgba(21,29,42,.86) 100%));
        --meal-edge: light-dark(rgba(15,23,42,.10), rgba(186,208,238,.22));
        --meal-soft: light-dark(linear-gradient(180deg, rgba(255,255,255,.92) 0%, rgba(242,246,252,.84) 100%),
                                linear-gradient(180deg, rgba(46,59,78,.92) 0%, rgba(36,47,63,.86) 100%));
        --meal-selected: light-dark(#FFFFFF, #465770);
        --meal-focus: light-dark(#A34722, #FFB391);
        --meal-font: -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI","PingFang SC","Microsoft YaHei",system-ui,sans-serif;
        --meal-cta: linear-gradient(180deg,#C7511E 0%,#B34315 100%);
        --meal-cta-hover: linear-gradient(180deg,#B54718 0%,#9E3910 100%);
        --cta-shadow: inset 0 2px 1px rgba(255,255,255,.38), inset 0 -1.5px 2px rgba(92,26,4,.26), 0 2px 3px rgba(15,23,42,.14), 0 8px 20px -2px rgba(179,67,21,.30);
        --card-shadow:
          inset 0 2.5px 1px var(--glass-glint),
          inset 1.5px -2px 2px var(--glass-refract-cool),
          inset -1.5px -1px 2px var(--glass-refract-warm),
          0 2px 0 light-dark(rgba(255,255,255,.78), rgba(255,255,255,.06)),
          0 4px 10px rgba(15,23,42,.08),
          0 16px 34px -8px rgba(15,23,42,.13);
        --trough-shadow:
          inset 0 2px 5px light-dark(rgba(15,23,42,.10), rgba(0,0,0,.38)),
          inset 0 -1px 0 var(--glass-glint),
          0 1px 0 light-dark(rgba(255,255,255,.75), rgba(255,255,255,.06));
        --lens-shadow:
          inset 0 2px 1px var(--glass-glint),
          inset 1.5px -1.5px 2px var(--glass-refract-warm),
          inset -1.5px -1.5px 2px var(--glass-refract-cool),
          0 1.5px 0 light-dark(rgba(15,23,42,.07), rgba(0,0,0,.32)),
          0 4px 10px rgba(15,23,42,.12),
          0 8px 18px -4px rgba(15,23,42,.14),
          0 3px 10px -2px rgba(199,81,30,.12);
      }
      .stApp {
        background-color:var(--glass-stage);
        background-image:
          radial-gradient(ellipse 68% 46% at 94% 0%,light-dark(rgba(255,204,170,.36),rgba(175,92,52,.18)),transparent 64%),
          radial-gradient(ellipse 64% 44% at 6% 4%,light-dark(rgba(182,216,255,.38),rgba(54,108,159,.22)),transparent 62%);
        background-attachment:fixed;
      }
      @media (min-width:641px), (hover:hover) and (pointer:fine) {
        /* Keep the page centered when opening a panel introduces a classic scrollbar. */
        .stMain {scrollbar-gutter:stable both-edges;}
        @supports not (scrollbar-gutter:stable both-edges) {
          .stMain {overflow-y:scroll;}
        }
      }
      .stMainBlockContainer {
        max-width:46rem; padding-bottom:max(3.5rem,env(safe-area-inset-bottom,0px));
      }
      :is(.stMain,[role="dialog"]) :is(h1,h2,h3,h4,p,button,label,input,textarea,summary,[data-testid="stText"]) {
        font-family:var(--meal-font);
      }
      .stMain h1, .stMain h2, .stMain h3 {
        font-family:var(--meal-font);font-weight:650;
        letter-spacing: -.025em;
        line-height: 1.3;
      }
      .stMain h1 {font-size: clamp(1.75rem, 5vw, 2.3rem);}
      .stMain h2 {font-size: 1.3rem;}
      .stMain h3 {font-size: 1.18rem;}
      .st-key-meal_header {flex-wrap: nowrap; gap: .5rem;}
      .st-key-meal_header .st-key-language_cache {display: none;}
      /* Storage components have no UI. Leave them mounted without adding flex gaps. */
      .st-key-diary_device, .st-key-pending_device {
        position: absolute; width: 0 !important; height: 0; overflow: hidden; pointer-events: none;
      }
      .st-key-meal_header h1 {margin: 0; padding: 0; white-space: nowrap;}
      .st-key-meal_header .st-key-ui_language_control {width: max-content; flex: none;}
      .st-key-meal_header .st-key-ui_language_control button {font-size: .84rem;}
      [class*="st-key-food_hits_"] .stButton button {
        justify-content: flex-start; text-align: start; white-space: normal; height: auto;
        min-height: 44px; padding-block: .55rem;
      }
      [class*="st-key-food_hits_"] .stButton button p {text-align: start; overflow-wrap: anywhere;}
      .st-key-review_header {flex-wrap: nowrap; align-items: center;}
      .st-key-review_photo {position: relative; flex: 0 0 92px; gap: 0;}
      .st-key-review_photo img {width: 92px; height: 92px; object-fit: cover; border-radius: .75rem;}
      .st-key-review_photo .stElementContainer:has(.stButton) {position: absolute; inset: 0; z-index: 1;}
      .st-key-review_photo .stButton button {width: 92px; height: 92px; background: transparent;
        border: 0; border-radius: .75rem; color: transparent;}
      .st-key-review_photo .stButton button * {color: transparent;}
      .st-key-review_photo .stButton button::after {content: ""; position: absolute; right: 5px; bottom: 5px;
        width: 21px; height: 21px; border-radius: 5px;
        background: linear-gradient(white,white) right 4px top 4px / 7px 2px,
                    linear-gradient(white,white) right 4px top 4px / 2px 7px,
                    linear-gradient(white,white) left 4px bottom 4px / 7px 2px,
                    linear-gradient(white,white) left 4px bottom 4px / 2px 7px, rgba(20,38,30,.72);
        background-repeat: no-repeat;}
      .st-key-review_photo .stButton button:is(:hover,:active) {background: rgba(0,0,0,.06);}
      .st-key-review_actions {flex: 1 1 0; min-width: 0; gap: .25rem;}
      .st-key-review_actions .stMarkdown [data-testid="stMarkdownContainer"],
      .st-key-review_summary .stMarkdown [data-testid="stMarkdownContainer"] {margin-bottom: 0;}
      .st-key-review_actions p {margin: 0;}
      .st-key-review_actions button {min-height: 44px; padding-inline: .6rem;}
      .st-key-review_summary {gap: .15rem;}
      [class*="st-key-review_row_"] {
        display:grid !important;grid-template-columns:minmax(0,1fr) max-content 44px;gap:.4rem;align-items:center;
        border-bottom:1px solid light-dark(#DDE0E4,#435164);padding:.12rem 0;
      }
      [class*="st-key-review_row_"] > div {min-width:0;max-width:100%;}
      [class*="st-key-review_row_"] [data-testid="stVerticalBlock"] {gap:0;}
      [class*="st-key-review_row_"] [data-testid="stText"] {font:550 1rem/1.35 var(--meal-font);white-space:normal;}
      [class*="st-key-review_row_"] :is(p,[data-testid="stCaptionContainer"]) {margin:0;}
      [class*="st-key-review_row_"] .stButton button {height:44px;width:44px;color:var(--dock-ink);background:transparent;border:0;}
      [class*="st-key-review_row_"] [data-testid="stPopoverButton"] {min-height:44px;white-space:nowrap;border-radius:.75rem;}
      [class*="st-key-meal_history_"] summary p {font-size:.84rem;line-height:1.5;color:var(--dock-ink);}
      [class*="st-key-meal_history_"] summary strong {font-size:1rem;font-weight:600;color:var(--meal-ink);}
      .st-key-receipt_summary {
        display:grid;grid-template-columns:minmax(0,1fr);align-items:center;gap:.65rem;
        padding:.62rem .78rem;border:1px solid var(--meal-edge);border-radius:1rem;
        background:light-dark(rgba(255,255,255,.66),rgba(31,41,56,.72));
        box-shadow:var(--card-shadow);
        -webkit-backdrop-filter:blur(16px) saturate(165%);backdrop-filter:blur(16px) saturate(165%);
      }
      .st-key-receipt_summary:has(.stImage) {grid-template-columns:54px minmax(0,1fr);}
      .st-key-receipt_summary img {height:54px;object-fit:cover;border-radius:.68rem;box-shadow:0 2px 6px rgba(15,23,42,.10);}
      .st-key-receipt_copy {display:grid;grid-auto-rows:max-content;min-width:0;gap:.2rem;line-height:1.4;}
      .st-key-receipt_copy [data-testid="stMarkdownContainer"] {margin-block:0;}
      .st-key-receipt_copy p {margin:0;line-height:inherit;}
      .st-key-receipt_copy [data-testid="stText"] {font:400 .94rem/1.4 var(--meal-font);overflow-wrap:anywhere;}
      :is(.stMain,[role="dialog"]) button:is([kind="primary"],[data-testid="stBaseButton-primaryFormSubmit"]):not(:disabled) {
        background:var(--meal-cta); border:1px solid transparent; border-radius:1rem; color:white; box-shadow:var(--cta-shadow);
      }
      :is(.stMain,[role="dialog"]) button:is([kind="primary"],[data-testid="stBaseButton-primaryFormSubmit"]) p {
        font-size:1rem; font-weight:650;line-height:1.35;
      }
      :is(.stMain,[role="dialog"]) button:is([kind="primary"],[data-testid="stBaseButton-primaryFormSubmit"]):hover:not(:disabled) {
        background:var(--meal-cta-hover);
        box-shadow:inset 0 1px 0.5px rgba(255,255,255,.32), 0 2px 4px rgba(15,23,42,.12), 0 8px 20px rgba(179,67,21,.28);
      }
      @media (prefers-reduced-motion:no-preference) {
        :is(.stMain,[role="dialog"]) button:is([kind="primary"],[data-testid="stBaseButton-primaryFormSubmit"]) {
          transition:box-shadow 160ms ease-out, scale 180ms ease-out;
          transition-timing-function:ease-out, linear(0, 0.35 16%, 0.88 38%, 1.03 62%, 1);
        }
        :is(.stMain,[role="dialog"]) button:is([kind="primary"],[data-testid="stBaseButton-primaryFormSubmit"]):active:not(:disabled) {
          scale:.98;
        }
      }
      .st-key-sample_chicken button {
        min-height:44px; padding:.48rem 1.08rem; border-radius:999px;
        border:1px solid color-mix(in oklab, #C7511E 36%, var(--meal-edge));
        background:light-dark(linear-gradient(180deg, rgba(255,255,255,.96) 0%, rgba(252,243,238,.90) 100%),
                              linear-gradient(180deg, rgba(50,62,80,.92) 0%, rgba(36,46,62,.88) 100%));
        color:light-dark(#9E3910, #FFB391);
        font-weight:650;
        box-shadow:var(--lens-shadow);
      }
      .st-key-sample_chicken button:hover:not(:disabled) {
        background:var(--meal-selected);
        border-color:color-mix(in oklab, #C7511E 54%, var(--meal-edge));
      }
      :where(.stMain,[role="dialog"]) button[kind="secondary"] {
        background:var(--meal-soft);border:1px solid var(--meal-edge);color:var(--meal-ink);
        border-radius:.95rem;
        box-shadow:inset 0 2px 1px var(--glass-glint), inset 0 -1.5px 2px var(--glass-refract-cool),
                   0 2px 4px rgba(15,23,42,.08), 0 6px 14px -4px rgba(15,23,42,.10);
      }
      :is(.stMain,[role="dialog"]) .stButtonGroup :is([role="radiogroup"],[role="group"]) {
        width:fit-content;max-width:100%;padding:4px;gap:3px;border-radius:999px;
        background:var(--glass-trough);border:1px solid var(--rail-edge);
        box-shadow:var(--trough-shadow);
      }
      :is(.stMain,[role="dialog"]) .stButtonGroup :is([role="radio"],button[kind="pills"],button[kind="pillsActive"]) {
        border:1px solid transparent;border-radius:999px;
        background:light-dark(rgba(255,255,255,.42),rgba(255,255,255,.06));
        color:var(--dock-ink);font-weight:600;
        box-shadow:inset 0 1px 0 light-dark(rgba(255,255,255,.68),rgba(255,255,255,.08));
      }
      :is(.stMain,[role="dialog"]) .stButtonGroup :is([role="radio"],button[kind="pills"],button[kind="pillsActive"]):is([aria-checked="true"],[aria-pressed="true"],[data-selected],[kind="pillsActive"]):not(:disabled) {
        background:light-dark(linear-gradient(180deg,#FFFFFF 0%,#F5F9FF 68%,#E8F1FF 100%),
                              linear-gradient(180deg,#586B86 0%,#3F4F66 100%));
        color:light-dark(#A34118,#FFB692);
        border:1px solid light-dark(rgba(199,81,30,.24),rgba(255,179,145,.34));
        border-radius:999px;
        box-shadow:var(--lens-shadow);
      }
      @media (prefers-reduced-motion:no-preference) {
        :is(.stMain,[role="dialog"]) .stButtonGroup :is([role="radio"],button[kind="pills"],button[kind="pillsActive"]) {
          transition:background-color 160ms ease-out, box-shadow 180ms ease-out, color 160ms ease-out, scale 160ms ease-out;
        }
        :is(.stMain,[role="dialog"]) .stButtonGroup :is([role="radio"],button[kind="pills"],button[kind="pillsActive"]):active:not(:disabled) {
          scale:.96;
        }
      }
      .stMain .stMultiSelect [data-tag]:not([aria-disabled="true"]) {
        background:var(--meal-selected);color:var(--meal-ink);
      }
      .stMain :is(.stMultiSelect, .stSelectbox) [data-focus-within]:not([data-invalid]),
      .stMain .stTextInput [data-baseweb="input"]:focus-within {
        border-color: #8D684F;
        outline: 2px solid #BC9277;
        outline-offset: 1px;
      }
      .stButtonGroup [role="radiogroup"] {position:relative;isolation:isolate;touch-action:pan-y pinch-zoom;}
      .stButtonGroup [role="radio"] {touch-action:pan-y pinch-zoom;user-select:none;}
      :is(.stMain,[role="dialog"]) .stButtonGroup [role="radio"]:not([aria-checked="true"]):is(:hover,[data-hovered],[data-pressed]) {
        color:var(--meal-ink);background:transparent;border-color:transparent;
      }
      /* Keep real selections in React Aria. Only draw the temporary lens during a held drag. */
      .stButtonGroup [role="radiogroup"].is-dragging::after {
        content:"";position:absolute;z-index:-1;pointer-events:none;
        left:var(--drag-x);top:var(--drag-y);width:var(--drag-width);height:var(--drag-height);
        border-radius:999px;background:var(--meal-selected);box-shadow:0 2px 6px rgba(15,23,42,.08);
      }
      .stButtonGroup [role="radiogroup"].is-dragging > [role="radio"] {
        background:transparent !important;box-shadow:none !important;
      }
      .stMain button:focus-visible, .stMain summary:focus-visible {
        outline: 3px solid var(--meal-focus);
        outline-offset: 2px;
      }
      /* The language and camera switches use one moving surface for both choices. */
      .stMain :is(.st-key-ui_language_control,.st-key-capture_mode) [role="radiogroup"] {
        position:relative;isolation:isolate;display:inline-grid;grid-template-columns:repeat(2,minmax(0,1fr));
        width:max-content;max-width:100%;gap:0;padding:3px;
      }
      .stMain :is(.st-key-ui_language_control,.st-key-capture_mode) [role="radiogroup"]::before {
        content:"";position:absolute;inset-block:3px;inset-inline-start:3px;width:calc((100% - 6px) / 2);
        border-radius:999px;
        background:light-dark(linear-gradient(180deg,#FFFFFF 0%,#F5F9FF 68%,#E9F1FF 100%),
                              linear-gradient(180deg,#586B86 0%,#3F4F66 100%));
        border:1px solid light-dark(rgba(15,23,42,.08),rgba(220,235,255,.26));
        box-shadow:var(--lens-shadow);
        transform:translateX(calc(var(--selected-slot,0) * 100%));pointer-events:none;
      }
      .stMain :is(.st-key-ui_language_control,.st-key-capture_mode) [role="radiogroup"]:has(> :nth-child(2)[aria-checked="true"]) {
        --selected-slot:1;
      }
      .stMain :is(.st-key-ui_language_control,.st-key-capture_mode) [role="radiogroup"] > button[role="radio"] {
        position:relative;z-index:1;width:100%;min-width:0;min-height:44px;margin:0;
        /* React Aria also styles first/last, pressed and hovered edges. The moving lens owns the whole surface. */
        border:0 !important;background:transparent !important;box-shadow:none !important;border-radius:999px;
      }
      .stMain :is(.st-key-ui_language_control,.st-key-capture_mode) [role="radio"]:focus-visible {
        outline:2px solid var(--meal-focus);outline-offset:-3px;
      }
      .stMain :is(.st-key-ui_language_control,.st-key-capture_mode) .is-dragging::before {visibility:hidden;}
      @media (prefers-reduced-motion:no-preference) {
        .stMain :is(.st-key-ui_language_control,.st-key-capture_mode) [role="radiogroup"]::before {
          transition:transform 260ms ease-out;
          transition-timing-function:linear(0, 0.285 11%, 0.676 23%, 0.934 36%, 1.028 49%, 1.024 62%, 1.005 76%, 0.998 89%, 1);
        }
      }
      :is(.st-key-day_strip,.st-key-training_calendar,.st-key-training_focus,[class*="st-key-hawker_card_"],
          [data-testid="stExpander"] > details) {
        background:var(--meal-card);border:1px solid var(--meal-edge);border-radius:1.25rem;
        -webkit-backdrop-filter:blur(26px) saturate(190%);backdrop-filter:blur(26px) saturate(190%);
        box-shadow:var(--card-shadow);
      }
      /* Nested expanders inside cards or dialogs step cleanly into recessed frosted glass. */
      :is(.st-key-day_strip,.st-key-training_calendar,.st-key-training_focus,[class*="st-key-hawker_card_"],[role="dialog"]) [data-testid="stExpander"] > details {
        background:var(--glass-trough);border:1px solid var(--rail-edge);border-radius:1rem;
        box-shadow:var(--trough-shadow);
      }
      :is(.st-key-day_strip,.st-key-training_calendar,.st-key-training_focus,[class*="st-key-hawker_card_"]) {padding:.9rem;}
      @supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))) {
        :root {--glass-rail:var(--meal-selected);--meal-card:var(--meal-selected);}
      }
      @media (prefers-reduced-transparency:reduce) {
        :root {--glass-rail:var(--meal-selected);--meal-card:var(--meal-selected);}
        .stApp {background-image:none;}
      }
      .st-key-day_strip {gap:.35rem;}
      .st-key-training_header {flex-wrap:nowrap;justify-content:space-between;}
      .st-key-training_header h2,.focus-heading h3 {margin:0;padding:0;}
      .st-key-training_header .stElementContainer:has(.stButton) {flex:0 0 auto;}
      .st-key-training_calendar {padding:.65rem .45rem;gap:.35rem;}
      .cal-weekdays,[class*="st-key-cal_week_"] {display:grid !important;grid-template-columns:repeat(7,minmax(0,1fr));gap:2px;}
      .cal-weekdays {text-align:center;font-size:.72rem;font-weight:600;}
      [class*="st-key-cal_day_"] {min-width:0 !important;width:100% !important;}
      [class*="st-key-cal_day_"] button {width:100%;min-height:54px;padding:3px 0;border:1px solid transparent;
        background:color-mix(in oklab,var(--day-tone) 11%,var(--meal-card));color:var(--meal-ink);border-radius:.62rem;
        box-shadow:inset 0 1px 0 light-dark(rgba(255,255,255,.55),rgba(255,255,255,.06));}
      @media (prefers-reduced-motion:no-preference) {
        [class*="st-key-cal_day_"] button {transition:scale 140ms ease-out, box-shadow 140ms ease-out;}
        [class*="st-key-cal_day_"] button:active {scale:.95;}
      }
      [class*="st-key-cal_day_"] button p {font-size:.69rem;line-height:1.15;white-space:normal;}
      [class*="st-key-cal_day_"] button em {position:absolute;width:1px;height:1px;padding:0;overflow:hidden;
        white-space:nowrap;clip-path:inset(50%);}
      [class*="st-key-cal_day_"] button strong {font-size:.95rem;font-variant-numeric:tabular-nums;}
      [class*="st-key-cal_day_"][class*="_today"] button {border-color:color-mix(in oklab,var(--meal-ink) 78%,transparent);}
      [class*="st-key-cal_day_"][class*="_selected"] button {
        background:color-mix(in oklab,var(--day-tone) 78%,#14201B);color:#FFFFFF;
        box-shadow:inset 0 1px 0 rgba(255,255,255,.28), 0 2px 6px rgba(15,23,42,.12), 0 5px 14px color-mix(in oklab,var(--day-tone) 32%,transparent);
      }
      [class*="st-key-cal_day_"][class*="_strength"],.focus-badge.strength {--day-tone:#D96B38;}
      [class*="st-key-cal_day_"][class*="_cardio"],.focus-badge.cardio {--day-tone:#2E7CF6;}
      [class*="st-key-cal_day_"][class*="_done"] {--day-tone:#1E9B75;}
      [class*="st-key-cal_day_"][class*="_rest"] {--day-tone:#9A9E9B;}
      .focus-badge.recovery {--day-tone:#8566E3;}
      .focus-heading {display:flex;flex-wrap:wrap;align-items:center;gap:.4rem .65rem;}
      .focus-badge {padding:.25rem .55rem;border-radius:.6rem;font-size:.83rem;font-weight:600;
        background:color-mix(in oklab,var(--day-tone) 15%,var(--meal-card));color:color-mix(in oklab,var(--day-tone) 62%,var(--meal-ink));}
      .focus-exercises {list-style:none;margin:0;padding:0 !important;}
      .focus-exercises li {display:flex;justify-content:space-between;align-items:baseline;gap:.55rem;
        padding:.42rem 0;border-top:1px solid light-dark(rgba(28,44,62,.09),rgba(235,242,247,.16));font-size:1rem;line-height:1.45;}
      .focus-exercises li span + span {text-align:end;color:var(--dock-ink);font-size:.88rem;font-variant-numeric:tabular-nums;}
      .st-key-session_meta {gap:.55rem;}
      .st-key-session_meta button {min-height:44px;background:transparent;border-color:transparent;color:var(--dock-ink);}
      .st-key-session_meta button p {font-size:.875rem;}
      .st-key-training_focus {gap:.4rem;}
      .st-key-focus_actions {
        display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);align-items:stretch;
      }
      .st-key-focus_actions > div {min-width:0;}
      .st-key-leave_practice button {color:var(--dock-ink);}
      .st-key-move_choices button {border-radius:1.5rem;min-height:44px;}
      .st-key-training_sources button {font-size:.86rem;text-decoration:underline;text-underline-offset:.22em;}
      .st-key-day_strip :is([data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"]) {
        margin-bottom: 0;
      }
      .st-key-day_strip p {margin: 0; line-height: 1.4;}
      .meal-meters {display: grid; gap: .75rem; margin-block: .25rem;}
      .macro-meters {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.6rem}
      .macro-meters .meal-meter-line {display:grid;gap:0}
      .macro-meters .meal-meter-line strong {font-size:1rem}
      .macro-meters .meal-meter-line small {font-size:.75rem}
      .meal-meter-line {
        display: flex; align-items: baseline; flex-wrap: wrap; column-gap: .5rem;
        font-variant-numeric: tabular-nums; line-height: 1.35;
      }
      .meal-meter-line > :not(.meal-label) {white-space:nowrap;}
      .st-key-health_heading {align-items:center;flex-wrap:nowrap;justify-content:space-between;}
      .st-key-health_heading .stElementContainer:has(.stButton) {flex:0 0 auto;}
      .meal-meter-line .meal-label {font-size: .88rem; margin-inline-end: auto;}
      .meal-meter-line strong {font-size: 1.18rem; line-height: 1.15;}
      .meal-meter-line small {font-size: .78rem; color: inherit; opacity: .83;}
      .meal-track {
        height: 6px; margin-top: .32rem; border-radius: 999px; overflow: hidden;
        background:
          repeating-linear-gradient(90deg, transparent 0 calc(25% - 1px), light-dark(rgba(15,23,42,.10),rgba(255,255,255,.16)) calc(25% - 1px) 25%),
          light-dark(rgba(15,23,42,.06),rgba(245,245,240,.14));
        box-shadow: inset 0 1px 1.5px rgba(15,23,42,.07);
      }
      .meal-track span {display: block; height: 100%; border-radius: inherit; background: #D96B38;}
      @media (prefers-reduced-motion:no-preference) {
        .meal-track span {transition: width 320ms ease-out;}
      }
      .macro-meters > :nth-child(1) .meal-track span {background:#1E9B75;}
      .macro-meters > :nth-child(2) .meal-track span {background:#2E7CF6;}
      .macro-meters > :nth-child(3) .meal-track span {background:#8566E3;}
      .meal-meters > :first-child .meal-track.above-range span {background:#C88A2E;}
      .meal-track.no-target {height: 2px; background: light-dark(rgba(15,23,42,.08),rgba(245,245,240,.16)); box-shadow: none;}
      .meal-rhythm {display: grid; grid-template-columns: repeat(7,minmax(0,1fr)); gap: 2px; margin: .15rem 0 .35rem;
                    list-style: none; padding: 0; padding-inline-start: 0 !important;}
      .meal-rhythm li {display: grid; justify-items: center; gap: .3rem; font-size: .78rem; font-variant-numeric: tabular-nums;}
      .meal-rhythm i {box-sizing: border-box; width: .72rem; height: .72rem; border: 1px solid #779281; border-radius: 50%;}
      .meal-rhythm .logged i {background: #1E9B75; border-color: #1E9B75;}
      .meal-rhythm .is-today {font-weight: 650;}
      .meal-rhythm .is-today i {box-shadow: 0 0 0 3px color-mix(in oklab, #1E9B75 22%, transparent);}
      :is(.st-key-day_strip, .st-key-home_before, .st-key-home_pending) [data-testid="stCaptionContainer"] {
        color: inherit; opacity: .84;
      }
      .st-key-home_after [data-testid="stText"] {
        font-family: inherit; white-space: pre-wrap; overflow-wrap: anywhere;
      }
      :is(.st-key-day_strip,.st-key-mituan_panel) button[kind="tertiary"] {
        min-height:44px; padding:.35rem .7rem; border:1px solid var(--meal-edge); border-radius:999px;
        background:var(--glass-rail); color:var(--dock-ink); font-weight:550;
      }
      @media (hover:hover) and (pointer:fine) {
        :is(.st-key-sync_health,.st-key-sync_health_done,.st-key-session_nutrition) button:not(:disabled):hover {
          background:var(--meal-selected);box-shadow:0 2px 6px rgba(15,23,42,.10);
        }
      }
      @media (prefers-reduced-motion:no-preference) {
        :is(.st-key-sync_health,.st-key-sync_health_done,.st-key-session_nutrition) button {
          transition:background-color 140ms ease-out,box-shadow 140ms ease-out;
        }
      }
      .st-key-day_strip .st-key-sync_health_done button {color:light-dark(#1E8E6E,#85DBBD);}
      .energy-ledger {
        display:grid;grid-template-columns:repeat(3,minmax(0,1fr));margin:.3rem 0;padding:0 !important;
        background:var(--glass-trough);border:1px solid var(--rail-edge);border-radius:1rem;
        box-shadow:var(--trough-shadow);
      }
      .energy-source {font-size:.75rem;line-height:1.4;color:var(--dock-ink);font-variant-numeric:tabular-nums;}
      .energy-source span {white-space:nowrap;}
      .energy-ledger > div {
        display:grid;grid-row:span 3;grid-template-rows:subgrid;min-width:0;
        padding:.48rem clamp(.28rem,1vw,.68rem);
      }
      .energy-ledger > div + div {border-inline-start:1px solid light-dark(rgba(15,23,42,.08),rgba(220,234,255,.14));}
      .energy-ledger dt {display:block;font-size:.70rem;font-weight:600;letter-spacing:.03em;text-transform:uppercase;line-height:1.3;color:var(--dock-ink);}
      .energy-ledger small {display:block;font-size:.74rem;line-height:1.25;color:var(--dock-ink);}
      .energy-ledger dd {
        display:grid;grid-row:span 2;grid-template-rows:subgrid;
        margin:0;font-variant-numeric:tabular-nums;
      }
      .energy-ledger strong {font-size:1.20rem;font-weight:700;letter-spacing:-.025em;line-height:1.3;color:var(--meal-ink);}
      .energy-ledger .deficit strong {color:light-dark(#146B52,#7CE0BE);}
      .energy-ledger .surplus strong {color:light-dark(#9E4518,#FFB38A);}
      .energy-ledger .range span {white-space:nowrap;}
      @media (max-width: 640px) {
        .st-key-protein_guide table {width:100%;table-layout:fixed;}
        .st-key-protein_guide :is(th,td) {padding:.3rem .2rem;font-size:.84rem;white-space:normal;}
        .st-key-protein_guide :is(th,td):first-child {width:42%;overflow-wrap:anywhere;}
        :is(.stMain,[role="dialog"]) :is(.stTextInput,.stNumberInput,.stDateInput) :is(input,[data-baseweb="input"],[data-baseweb="base-input"]),
        :is(.stMain,[role="dialog"]) input[role="combobox"] {
          box-sizing:border-box;min-height:44px;
        }
        .stMainBlockContainer {padding:4.2rem 1rem max(3.5rem, env(safe-area-inset-bottom,0px));}
        .streamlit-embedded .stAppHeader:empty {display:none;}
        .streamlit-embedded:has(.stAppHeader:empty) .stMainBlockContainer {padding-top:.65rem;}
        .stMainBlockContainer > [data-testid="stVerticalBlock"], .st-key-home_after {gap:.55rem;}
        .st-key-home_after [data-testid="stMarkdownContainer"] p {margin-block:0;}
        .st-key-day_strip {padding:.55rem .72rem .6rem;gap:.25rem;}
        .meal-meters {gap:.48rem;margin-block:.1rem;}
        .macro-meters .meal-meter-line {display:flex;flex-wrap:wrap;gap:0 .18rem;}
        .macro-meters .meal-label {flex-basis:100%;}
        .st-key-day_strip [data-testid="stExpander"] summary {padding-block:.28rem;}
        .st-key-meal_header h1 {font-size: clamp(1.45rem, 6vw, 1.85rem);}
        .stMain :is(.stButton, .stFormSubmitButton, .stButtonGroup) button {min-height: 44px;}
        [class*="-eaten-"] [role="radiogroup"] {
          display: grid;
          grid-template-columns: repeat(5, minmax(44px, 1fr));
          width: 100%; gap: 0; overflow-x: auto;
        }
        [class*="-eaten-"] [role="radio"] {
          min-height: 44px; min-width: 44px; width: 100%; padding-inline: .18rem;
          white-space: nowrap;
        }
        .stMain details > summary {min-height: 44px; align-content: center;}
        .st-key-body_measurements [data-testid="stHorizontalBlock"] {flex-direction: column; gap: .45rem;}
        .st-key-body_measurements [data-testid="stColumn"] {min-width: 100% !important;}
        :is(.st-key-daily_balance,.st-key-meal_totals) [data-testid="stHorizontalBlock"] {
          flex-direction: row; flex-wrap: nowrap; gap: .7rem;
        }
        :is(.st-key-daily_balance,.st-key-meal_totals) [data-testid="stColumn"] {
          flex: 1 1 0 !important; min-width: 0 !important; width: auto !important;
        }
        :is(.st-key-daily_balance,.st-key-meal_totals) [data-testid="stMetricValue"] {font-size: 1.35rem;}
      }
    </style>
    """)


def coverage_note(partial_count, legacy_count):
    notes = []
    if partial_count:
        notes.append(tr(f"{partial_count} 餐部分记录", f"partial meals: {partial_count}"))
    if legacy_count:
        notes.append(tr(f"{legacy_count} 餐旧记录待核对", f"older meals to check: {legacy_count}"))
    return tr("、", "; ").join(notes)


def _open_training():
    st.session_state.section = "训练安排"


def _meter(label, value, unit, current, target, bounds, complete, *, show_value=True):
    value_text = f"{value} {unit}"
    tone = "no-target"
    attrs = 'aria-hidden="true"'
    fill = 0
    if bounds and bounds[0] > 0:
        low, high = bounds
        fill = min(100, max(0, current / low * 100))
        tone = "in-range" if complete and current >= low else ""
        if complete and high is not None and current > high:
            tone = "above-range"
        attrs = (f'role="progressbar" aria-label="{escape(label)}" aria-valuemin="0" aria-valuemax="100" '
                 f'aria-valuenow="{round(fill)}" aria-valuetext="{escape(value_text + ", " + target)}"')
    reading = f'<span><strong>{escape(value)}</strong> <small>{unit}</small></span>' if show_value else ""
    reference = f' <small>{escape(target)}</small>' if target else ""
    return (f'<div><div class="meal-meter-line"><span class="meal-label">{escape(label)}</span>'
            f'{reading}{reference}</div>'
            f'<div class="meal-track {tone}" {attrs}><span style="width:{fill:.2f}%"></span></div></div>')


def day_strip(today, plan, eaten, meal_count, partial_count=0, legacy_count=0, records=(), *, db_path=None, health=None):
    kcal, protein = eaten["kcal"], eaten["protein_g"]
    note = coverage_note(partial_count, legacy_count)
    kcal_target, protein_target = "", ""
    heading = tr("今天已记", "Logged today")
    if plan:
        kcal_target = tr(f"参考 {span(plan.kcal)}", f"Target {span(plan.kcal)}")
        protein_target = tr(f"目标 {plan.protein_g}\u00a0g", f"Target {plan.protein_g}\u00a0g")
        theme = tr(*THEMES[plan.theme if plan.training else "rest"])
        heading = tr(f"{today.month} 月 {today.day} 日 · {theme}", f"{today:%d %b} · {theme}")
    energy_meter = _meter(tr("热量", "Energy"), f"{kcal:.0f}", "kcal", kcal, kcal_target,
                          plan.kcal if plan else None, not note, show_value=not (health and plan and plan.output_kcal))
    macros = []
    for key, name in (("protein_g", tr("蛋白", "Protein")), ("carb_g", tr("碳水", "Carbs")), ("fat_g", tr("脂肪", "Fat"))):
        amount = eaten.get(key, 0)
        goal = getattr(plan, key, None)
        macros.append(_meter(name, f"{amount:.0f}", "g", amount, f"/ {goal}\u00a0g" if goal else "",
                             (goal, goal) if goal else None, not note))
    with st.container(key="day_strip"):
        with st.container(horizontal=True, gap="small", key="health_heading"):
            st.markdown(f"**{heading}**")
            sync_button(today, db_path, health)
        energy_ledger(plan, kcal, health, bool(note))
        st.html(f'<div class="meal-meters">{energy_meter}<div class="macro-meters">{"".join(macros)}</div></div>')
        if note:
            st.markdown(tr(f"以上是已记小计，含{note}。", f"Logged subtotal, including {note}."))
        elif plan and meal_count:
            low, high = plan.kcal
            if kcal < low:
                remaining = span((low - kcal, high - kcal))
                feedback = tr(f"今天还余约 {remaining} kcal", f"About {remaining} kcal left today")
            elif kcal <= high:
                feedback = tr("今天的热量已在参考范围内", "Today's energy is within your reference range")
            else:
                feedback = tr("今天吃得很扎实，下一餐照自己的胃口来。", "A hearty day. Let your appetite guide your next meal.")
            st.markdown(feedback)
            if not health:
                target = meal_target(plan, eaten, records)
                st.caption(tr(*daily_hint(plan, eaten, target.veg_gap, datetime.now(SG_TIME).hour)))
        if plan:
            with st.expander(tr("目标明细", "Target details")):
                if health:
                    st.caption(tr("穿戴设备的活动能量是估算值，部分设备与活动的误差会超过 20%。",
                                  "Wearable activity energy is an estimate. Errors can exceed 20% depending on the device and activity.") +
                               " [Shcherbina et al.](https://doi.org/10.3390/jpm7020003)")
                if meal_count and not note:
                    left = max(0, plan.protein_g - protein)
                    st.caption(tr(f"蛋白质还余 {left:.1f}\u00a0g", f"{left:.1f}\u00a0g protein left"))
                st.caption(tr("三大营养素按热量区间中点估算，碳水和蛋白每克 4 kcal，脂肪每克 9 kcal。训练日配比是可调整的计划参考。",
                              "Macro estimates use the midpoint of your energy range, at 4/4/9 kcal per gram of carbs, protein and fat. Workout-day splits are planning estimates."))
                st.markdown("[HPB · My Healthy Plate](https://www.healthhub.sg/well-being-and-lifestyle/food-diet-and-nutrition/plan-your-meals-with-my-healthy-plate) · [DRI · AMDR](https://www.nationalacademies.org/read/27957/chapter/5)")
                st.button(tr("调整训练安排", "Adjust training"), on_click=_open_training, key="home_training")


def _adjusted_portion(input_data):
    labels = {0: ("没吃", "none eaten"), .25: ("吃了四分之一", "a quarter eaten"),
              .5: ("吃了半份", "half eaten"), .75: ("吃了四分之三", "three quarters eaten")}
    for key, share in input_data.get("eaten_fractions", {}).items():
        if share in labels and (food := load_foods().get(key)):
            return f"{food_name(food)}{tr('，', ' · ')}{tr(*labels[share])}"
    return None


def _meal_names(items):
    names = tr("、", ", ").join(_record_name(item) for item in items[:2])
    if len(items) > 2:
        names += tr(f" 等 {len(items)} 项", f" + {len(items) - 2} more")
    return names


def meal_time(record):
    if stamp := record["input"].get("captured_at"):
        try:
            return datetime.fromisoformat(stamp).astimezone(SG_TIME)
        except (TypeError, ValueError):
            pass
    return record["at"]


def saved_receipt(record, *, just_saved, number=None, db_path=None):
    status = coverage_status(record)
    if status == "complete":
        title = tr("这餐已记入日记", "Meal added to diary") if just_saved else tr("最近一餐", "Last meal")
    else:
        title = tr("这餐已记录的小计", "Logged meal subtotal")
    if number:
        title = tr(f"第 {number} 餐", f"Meal {number}") + " · " + title
    photo = meal_thumbnail(record["id"], db_path=db_path) if record.get("has_thumbnail") else None
    with st.container(horizontal=True, vertical_alignment="center", key="receipt_summary"):
        if photo:
            st.image(photo, width=54, alt=tr("这餐的照片", "Meal photo"))
        with st.container(key="receipt_copy"):
            st.markdown(f"**{title}**")
            st.text(_meal_names(record.get("items", [])))
    totals = record["totals"]
    adjustment = _adjusted_portion(record["input"]) if just_saved else None
    if adjustment:
        protein = totals["protein_g"]
        st.caption(tr(f"{adjustment} · 蛋白质 {protein:.1f}\u00a0g。",
                      f"{adjustment} · {protein:.1f}\u00a0g protein."))
    if status == "partial" and (missing := record["input"].get("unmatched_foods")):
        st.caption(tr("未计入：", "Not counted: ") + tr("、".join(missing), ", ".join(record["input"].get("unmatched_foods_en") or missing)))


def _record_name(item):
    if item.get("source_code") == "package-label":
        return item.get("name") or tr("包装食品", "Packaged food")
    food = load_foods().get(item.get("food_id"))
    if food:
        return food_name(food)
    if st.session_state.get("ui_lang") == "en":
        return item.get("source_name") or item["name"]
    return item["name"]


def diary_rhythm(today, *, db_path=None):
    logged = recent_activity(today, db_path=db_path)
    title = tr("最近 7 天", "Last 7 days")
    st.header(title)
    dots = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        active = day in logged
        state = tr("有记录", "activity logged") if active else tr("暂无记录", "no activity logged")
        label = f"{day.isoformat()} · {state}"
        text = tr("今天", "Today") if day == today else str(day.day)
        classes = ("logged " if active else "") + ("is-today" if day == today else "")
        dots.append(f'<li class="{classes}" aria-label="{label}" title="{label}"><i aria-hidden="true"></i>{text}</li>')
    st.html(f'<ol class="meal-rhythm" aria-label="{title}">{"".join(dots)}</ol>')


def meal_history(records, day=None, *, db_path=None):
    if not records:
        st.caption(tr("暂无餐食记录", "No meals logged"))
        return
    total = total_nutrients([record["totals"] for record in records])
    statuses = [coverage_status(record) for record in records]
    note = coverage_note(statuses.count("partial"), statuses.count("legacy_review"))
    qualifier = tr(f"（含 {note}）", f" ({note})") if note else ""
    st.markdown(tr(f"**{len(records)} 餐 · 约 {total['kcal']:.0f} kcal{qualifier}**", f"**Meals: {len(records)} · About {total['kcal']:.0f} kcal{qualifier}**"))
    st.caption(tr(f"蛋白质 {total['protein_g']:.1f}\u00a0g · 碳水 {total['carb_g']:.1f}\u00a0g · 脂肪 {total['fat_g']:.1f}\u00a0g", f"Protein {total['protein_g']:.1f}\u00a0g · Carbs {total['carb_g']:.1f}\u00a0g · Fat {total['fat_g']:.1f}\u00a0g"))
    ordered = sorted(zip(records, statuses), key=lambda pair: (meal_time(pair[0]), pair[0]["id"]), reverse=True)
    for index, (record, status) in enumerate(ordered):
        items = record["items"]
        if not items:
            continue
        number = len(ordered) - index
        title = _meal_names(items)
        original = record["input"]
        if status == "partial":
            title += tr("（部分记录）", " (partial)")
        elif status == "legacy_review":
            title += tr("（旧记录待核对）", " (older entry to review)")
        stamp = (datetime.fromisoformat(original["captured_at"]).astimezone(SG_TIME)
                 if original.get("captured_at") else record["at"])
        meal_meta = tr(f"第 {number} 餐", f"Meal {number}") + f" · {stamp:%H:%M}"
        kcal = tr(f"约 {record['totals']['kcal']:.0f} kcal", f"~{record['totals']['kcal']:.0f} kcal")
        expanded_meals = st.session_state.setdefault("expanded_meals", set())
        details = st.expander(f"**{title}**  \n{meal_meta} · {kcal}",
                              key=f"meal_history_{record['id']}", on_change="rerun",
                              expanded=record["id"] in expanded_meals)
        if details.open:
            expanded_meals.add(record["id"])
        else:
            expanded_meals.discard(record["id"])
        with details:
            if details.open and record.get("has_thumbnail") and (photo := meal_thumbnail(record["id"], db_path=db_path)):
                st.image(photo, width=240, alt=tr("这餐的照片", "Photo of this meal"))
            if original.get("method") == "label":
                from label_ui import label_history
                label_history(items[0])
                if usage := original.get("token_usage"):
                    st.caption(tr(f"标签识别 · 输入 {usage['input_tokens']}，输出 {usage['output_tokens']} tokens",
                                  f"Label scan · {usage['input_tokens']} input and {usage['output_tokens']} output tokens"))
            else:
                weight = sum(item["confirmed_g"] for item in items)
                served = original.get("served_grams")
                if served:
                    st.write(tr(f"盘中 {sum(served.values())}\u00a0g · 实际计入 {weight}\u00a0g", f"Served {sum(served.values())}\u00a0g · Eaten {weight}\u00a0g"))
                else:
                    st.write(tr(f"实际计入 {weight}\u00a0g", f"Eaten: {weight}\u00a0g"))
                for item in items:
                    st.markdown(f"{_record_name(item)} · {item['confirmed_g']}\u00a0g · "
                                + tr(f"约 {item['nutrients']['kcal']:.0f} kcal　[来源]", f"About {item['nutrients']['kcal']:.0f} kcal · [Source]")
                                + f"({item['source_url']})")
                if status == "partial" and original.get("unmatched_foods"):
                    st.caption(tr("尚未计入：", "Not counted: ") + tr("、".join(original["unmatched_foods"]), ", ".join(original.get("unmatched_foods_en") or original["unmatched_foods"])))
                elif status == "legacy_review":
                    st.caption(tr("当时未自动匹配：", "Unmatched items: ") + tr("、".join(original["unmatched_foods"]), ", ".join(original.get("unmatched_foods_en") or original["unmatched_foods"])))
                    st.caption(tr("旧版未保存逐项核对结果，以上为当时记入的食物小计。", "This older entry shows the subtotal of foods that were logged."))
                notes = original.get("uncertain_items", original.get("unmatched", []))
                if notes:
                    st.caption(tr("识别备注：", "Photo notes: ") + tr("、".join(notes), ", ".join(original.get("uncertain_items_en") or notes)))
                if usage := original.get("token_usage"):
                    with st.expander(tr("本次识别用量", "Recognition usage")):
                        st.caption(tr(f"{original.get('model', '照片识别')} · 输入 {usage['input_tokens']:,} · "
                                      f"输出 {usage['output_tokens']:,} · 合计 {usage['total_tokens']:,} tokens",
                                      f"{original.get('model', 'Photo scan')} · Input {usage['input_tokens']:,} · "
                                      f"Output {usage['output_tokens']:,} · Total {usage['total_tokens']:,} tokens"))
            if details.open:
                _delete_history_entry(record["id"], db_path)


def _delete_history_entry(meal_id, db_path):
    confirming = st.session_state.get("delete_diary_entry") == meal_id
    if not confirming:
        st.button(tr("删除这餐", "Delete meal"), key=f"delete-meal-{meal_id}",
                  on_click=st.session_state.update, args=({"delete_diary_entry": meal_id},))
        return
    st.caption(tr("删除后，当天的营养合计也会更新。", "Deleting this meal also updates the day's totals."))
    with st.container(horizontal=True):
        if st.button(tr("确认删除这餐", "Confirm deletion"), key=f"delete-confirm-{meal_id}"):
            delete_meal(meal_id, db_path)
            if (st.session_state.get("receipt") or {}).get("id") == meal_id:
                st.session_state.pop("receipt")
            st.session_state.pop("delete_diary_entry", None)
            st.rerun()
        st.button(tr("取消", "Cancel"), key=f"delete-cancel-{meal_id}",
                  on_click=st.session_state.pop, args=("delete_diary_entry", None))
