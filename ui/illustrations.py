"""
CampusMind AI — Custom SVG Illustrations
========================================

Consistent 3D-style layered vector illustrations for the homepage
feature cards and study suite entry cards.

Every illustration shares a unified 240x116 viewBox, deep-navy glass
surfaces, electric blue (#3B82F6 / #60A5FA) and subtle purple
(#8B5CF6 / #A78BFA) lighting, and clean geometric depth.
"""


def get_feature_illustration(name: str) -> str:
    """Return a custom inline SVG illustration by feature key."""
    return _ILLUSTRATIONS.get(name, _ILLUSTRATIONS["ask_notes"])


_ILLUSTRATIONS: dict[str, str] = {
    "ask_notes": """
    <svg class="cm-illus-svg" viewBox="0 0 240 116" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <radialGradient id="g_ask_glow" cx="50%" cy="45%" r="55%">
          <stop offset="0%" stop-color="#3B82F6" stop-opacity="0.35"/>
          <stop offset="100%" stop-color="#0B1124" stop-opacity="0"/>
        </radialGradient>
        <linearGradient id="g_ask_doc" x1="60" y1="18" x2="155" y2="104" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#1E2B4D"/>
          <stop offset="100%" stop-color="#0F172A"/>
        </linearGradient>
        <linearGradient id="g_ask_bubble" x1="120" y1="24" x2="196" y2="82" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#3B82F6"/>
          <stop offset="100%" stop-color="#6366F1"/>
        </linearGradient>
      </defs>
      <ellipse cx="120" cy="60" rx="95" ry="48" fill="url(#g_ask_glow)"/>
      <!-- Back stacked page -->
      <rect x="46" y="24" width="76" height="78" rx="10" transform="rotate(-6 46 24)" fill="#131C36" stroke="#334155" stroke-width="1.2"/>
      <!-- Main PDF card -->
      <rect x="58" y="18" width="84" height="82" rx="11" fill="url(#g_ask_doc)" stroke="#60A5FA" stroke-opacity="0.45" stroke-width="1.4"/>
      <rect x="70" y="32" width="42" height="6" rx="3" fill="#60A5FA" fill-opacity="0.75"/>
      <rect x="70" y="45" width="58" height="4.5" rx="2.25" fill="#94A3B8" fill-opacity="0.45"/>
      <rect x="70" y="55" width="50" height="4.5" rx="2.25" fill="#94A3B8" fill-opacity="0.35"/>
      <rect x="70" y="65" width="38" height="4.5" rx="2.25" fill="#94A3B8" fill-opacity="0.28"/>
      <!-- Citation tag -->
      <rect x="70" y="79" width="44" height="12" rx="6" fill="#1D4ED8" fill-opacity="0.45" stroke="#60A5FA" stroke-opacity="0.5"/>
      <circle cx="77" cy="85" r="2.2" fill="#93C5FD"/>
      <rect x="82" y="83.5" width="24" height="3" rx="1.5" fill="#DBEAFE"/>
      <!-- 3D Chat bubble -->
      <rect x="120" y="24" width="78" height="48" rx="14" fill="url(#g_ask_bubble)" stroke="#93C5FD" stroke-opacity="0.65" stroke-width="1.2"/>
      <path d="M134 72L126 82L146 72H134Z" fill="#4F46E5"/>
      <rect x="133" y="38" width="50" height="5" rx="2.5" fill="#FFFFFF" fill-opacity="0.92"/>
      <rect x="133" y="49" width="36" height="5" rx="2.5" fill="#DBEAFE" fill-opacity="0.75"/>
      <!-- Sparkle accent -->
      <path d="M196 14L198.5 20.5L205 23L198.5 25.5L196 32L193.5 25.5L187 23L193.5 20.5L196 14Z" fill="#A78BFA"/>
    </svg>
    """,
    "exam_prep": """
    <svg class="cm-illus-svg" viewBox="0 0 240 116" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <radialGradient id="g_exam_glow" cx="50%" cy="50%" r="52%">
          <stop offset="0%" stop-color="#8B5CF6" stop-opacity="0.35"/>
          <stop offset="100%" stop-color="#0B1124" stop-opacity="0"/>
        </linearGradient>
        <linearGradient id="g_exam_board" x1="68" y1="16" x2="165" y2="104" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#1E1B4B"/>
          <stop offset="100%" stop-color="#0F172A"/>
        </linearGradient>
        <linearGradient id="g_exam_ring" x1="150" y1="30" x2="196" y2="76" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#A78BFA"/>
          <stop offset="100%" stop-color="#3B82F6"/>
        </linearGradient>
      </defs>
      <ellipse cx="120" cy="58" rx="92" ry="46" fill="url(#g_exam_glow)"/>
      <!-- Clipboard base -->
      <rect x="64" y="18" width="90" height="84" rx="12" fill="url(#g_exam_board)" stroke="#A78BFA" stroke-opacity="0.45" stroke-width="1.4"/>
      <rect x="92" y="12" width="34" height="12" rx="6" fill="#7C3AED" stroke="#C4B5FD" stroke-width="1.1"/>
      <!-- Checklist rows -->
      <rect x="76" y="36" width="12" height="12" rx="4" fill="#3B82F6" fill-opacity="0.35" stroke="#60A5FA"/>
      <path d="M79 42L81.5 44.5L85.5 39.5" stroke="#93C5FD" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      <rect x="95" y="39.5" width="44" height="5" rx="2.5" fill="#E2E8F0" fill-opacity="0.8"/>

      <rect x="76" y="56" width="12" height="12" rx="4" fill="#8B5CF6" fill-opacity="0.35" stroke="#A78BFA"/>
      <path d="M79 62L81.5 64.5L85.5 59.5" stroke="#DDD6FE" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      <rect x="95" y="59.5" width="38" height="5" rx="2.5" fill="#CBD5E1" fill-opacity="0.6"/>

      <rect x="76" y="76" width="12" height="12" rx="4" fill="#1E293B" stroke="#475569"/>
      <rect x="95" y="79.5" width="46" height="5" rx="2.5" fill="#94A3B8" fill-opacity="0.38"/>
      <!-- Floating A+ target ring -->
      <circle cx="166" cy="56" r="24" fill="#0F172A" stroke="#334155" stroke-width="4"/>
      <path d="M166 32A24 24 0 1 1 144.5 66.5" stroke="url(#g_exam_ring)" stroke-width="4.5" stroke-linecap="round"/>
      <path d="M161 56L164.5 59.5L172 51.5" stroke="#A78BFA" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
      <!-- Accent dot -->
      <circle cx="48" cy="40" r="3" fill="#60A5FA" fill-opacity="0.7"/>
      <circle cx="194" cy="24" r="2.5" fill="#C4B5FD" fill-opacity="0.8"/>
    </svg>
    """,
    "smart_notes": """
    <svg class="cm-illus-svg" viewBox="0 0 240 116" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <radialGradient id="g_notes_glow" cx="50%" cy="50%" r="55%">
          <stop offset="0%" stop-color="#22D3EE" stop-opacity="0.3"/>
          <stop offset="100%" stop-color="#0B1124" stop-opacity="0"/>
        </radialGradient>
        <linearGradient id="g_notes_card" x1="48" y1="22" x2="188" y2="98" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#162344"/>
          <stop offset="100%" stop-color="#0E172E"/>
        </linearGradient>
        <linearGradient id="g_notes_beam" x1="120" y1="14" x2="120" y2="54" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#67E8F9"/>
          <stop offset="100%" stop-color="#3B82F6"/>
        </linearGradient>
      </defs>
      <ellipse cx="120" cy="60" rx="92" ry="46" fill="url(#g_notes_glow)"/>
      <!-- Open notebook spread -->
      <path d="M46 32C46 27.6 49.6 24 54 24H116V94H54C49.6 94 46 90.4 46 86V32Z" fill="url(#g_notes_card)" stroke="#38BDF8" stroke-opacity="0.45" stroke-width="1.3"/>
      <path d="M194 32C194 27.6 190.4 24 186 24H124V94H186C190.4 94 194 90.4 194 86V32Z" fill="url(#g_notes_card)" stroke="#818CF8" stroke-opacity="0.45" stroke-width="1.3"/>
      <rect x="117" y="23" width="6" height="72" rx="3" fill="#1E293B"/>
      <!-- Left page structured lines -->
      <rect x="58" y="37" width="44" height="6" rx="3" fill="#67E8F9" fill-opacity="0.85"/>
      <rect x="58" y="50" width="46" height="4" rx="2" fill="#94A3B8" fill-opacity="0.45"/>
      <rect x="58" y="60" width="38" height="4" rx="2" fill="#94A3B8" fill-opacity="0.35"/>
      <rect x="58" y="72" width="42" height="10" rx="4" fill="#0EA5E9" fill-opacity="0.22" stroke="#38BDF8" stroke-opacity="0.4"/>
      <!-- Right page summary nodes -->
      <circle cx="141" cy="43" r="5" fill="#3B82F6" fill-opacity="0.35" stroke="#60A5FA"/>
      <rect x="151" y="40.5" width="30" height="5" rx="2.5" fill="#E2E8F0" fill-opacity="0.8"/>
      <circle cx="141" cy="60" r="5" fill="#8B5CF6" fill-opacity="0.35" stroke="#A78BFA"/>
      <rect x="151" y="57.5" width="26" height="5" rx="2.5" fill="#CBD5E1" fill-opacity="0.65"/>
      <circle cx="141" cy="77" r="5" fill="#22D3EE" fill-opacity="0.3" stroke="#67E8F9"/>
      <rect x="151" y="74.5" width="32" height="5" rx="2.5" fill="#CBD5E1" fill-opacity="0.5"/>
      <!-- AI prism star above -->
      <path d="M120 8L123 16L131 19L123 22L120 30L117 22L109 19L117 16L120 8Z" fill="url(#g_notes_beam)"/>
    </svg>
    """,
    "subject_library": """
    <svg class="cm-illus-svg" viewBox="0 0 240 116" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <radialGradient id="g_lib_glow" cx="50%" cy="52%" r="54%">
          <stop offset="0%" stop-color="#6366F1" stop-opacity="0.38"/>
          <stop offset="100%" stop-color="#0B1124" stop-opacity="0"/>
        </radialGradient>
        <linearGradient id="g_lib_b1" x1="56" y1="28" x2="88" y2="96" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#3B82F6"/>
          <stop offset="100%" stop-color="#1D4ED8"/>
        </linearGradient>
        <linearGradient id="g_lib_b2" x1="92" y1="20" x2="128" y2="96" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#8B5CF6"/>
          <stop offset="100%" stop-color="#5B21B6"/>
        </linearGradient>
        <linearGradient id="g_lib_b3" x1="132" y1="30" x2="178" y2="96" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#1E2B4D"/>
          <stop offset="100%" stop-color="#0F172A"/>
        </linearGradient>
      </defs>
      <ellipse cx="120" cy="60" rx="92" ry="46" fill="url(#g_lib_glow)"/>
      <!-- Shelf base -->
      <rect x="44" y="94" width="152" height="6" rx="3" fill="#1E293B" stroke="#334155"/>
      <!-- Book 1 -->
      <rect x="58" y="30" width="28" height="64" rx="6" fill="url(#g_lib_b1)" stroke="#93C5FD" stroke-opacity="0.6"/>
      <rect x="64" y="42" width="16" height="4" rx="2" fill="#DBEAFE" fill-opacity="0.9"/>
      <rect x="64" y="50" width="12" height="3" rx="1.5" fill="#DBEAFE" fill-opacity="0.55"/>
      <!-- Book 2 -->
      <rect x="92" y="20" width="32" height="74" rx="6" fill="url(#g_lib_b2)" stroke="#C4B5FD" stroke-opacity="0.65"/>
      <rect x="99" y="34" width="18" height="4" rx="2" fill="#EDE9FE" fill-opacity="0.9"/>
      <circle cx="108" cy="74" r="5" fill="#DDD6FE" fill-opacity="0.35" stroke="#EDE9FE"/>
      <!-- Book 3 tilted -->
      <rect x="132" y="30" width="30" height="64" rx="6" transform="rotate(8 132 30)" fill="url(#g_lib_b3)" stroke="#818CF8" stroke-opacity="0.65" stroke-width="1.3"/>
      <rect x="139" y="43" width="16" height="4" rx="2" transform="rotate(8 139 43)" fill="#818CF8"/>
      <!-- Floating indexed badge -->
      <circle cx="182" cy="30" r="10" fill="#1E293B" stroke="#60A5FA" stroke-width="1.3"/>
      <path d="M178 30L181 33L186.5 27" stroke="#60A5FA" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
    """,
    "study_buddy": """
    <svg class="cm-illus-svg" viewBox="0 0 240 116" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <radialGradient id="g_buddy_glow" cx="50%" cy="50%" r="54%">
          <stop offset="0%" stop-color="#3B82F6" stop-opacity="0.36"/>
          <stop offset="100%" stop-color="#0B1124" stop-opacity="0"/>
        </radialGradient>
        <linearGradient id="g_buddy_bot" x1="82" y1="22" x2="158" y2="94" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#2563EB"/>
          <stop offset="100%" stop-color="#6366F1"/>
        </linearGradient>
      </defs>
      <ellipse cx="120" cy="58" rx="90" ry="44" fill="url(#g_buddy_glow)"/>
      <!-- Head/core orb -->
      <rect x="82" y="24" width="76" height="58" rx="20" fill="url(#g_buddy_bot)" stroke="#93C5FD" stroke-opacity="0.6" stroke-width="1.5"/>
      <rect x="94" y="37" width="52" height="28" rx="11" fill="#0B1124"/>
      <circle cx="110" cy="51" r="4.5" fill="#60A5FA"/>
      <circle cx="130" cy="51" r="4.5" fill="#A78BFA"/>
      <path d="M113 59C116 62 124 62 127 59" stroke="#93C5FD" stroke-width="2" stroke-linecap="round"/>
      <!-- Antenna spark -->
      <line x1="120" y1="14" x2="120" y2="24" stroke="#93C5FD" stroke-width="2" stroke-linecap="round"/>
      <circle cx="120" cy="12" r="4" fill="#67E8F9"/>
      <!-- Side floating prompt chips -->
      <rect x="38" y="42" width="32" height="14" rx="7" fill="#172554" stroke="#60A5FA" stroke-opacity="0.5"/>
      <rect x="170" y="58" width="34" height="14" rx="7" fill="#2E1065" stroke="#A78BFA" stroke-opacity="0.5"/>
    </svg>
    """,
    "exam_arena": """
    <svg class="cm-illus-svg" viewBox="0 0 240 116" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <radialGradient id="g_arena_glow" cx="50%" cy="50%" r="54%">
          <stop offset="0%" stop-color="#A855F7" stop-opacity="0.34"/>
          <stop offset="100%" stop-color="#0B1124" stop-opacity="0"/>
        </radialGradient>
        <linearGradient id="g_arena_cup" x1="94" y1="20" x2="146" y2="88" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#A78BFA"/>
          <stop offset="100%" stop-color="#3B82F6"/>
        </linearGradient>
      </defs>
      <ellipse cx="120" cy="58" rx="90" ry="44" fill="url(#g_arena_glow)"/>
      <!-- Shield / Trophy -->
      <path d="M120 18L158 32V58C158 79 141 94 120 100C99 94 82 79 82 58V32L120 18Z" fill="#161D3A" stroke="url(#g_arena_cup)" stroke-width="2"/>
      <path d="M120 34L124.5 44L135.5 45.5L127.5 53L129.5 64L120 58.8L110.5 64L112.5 53L104.5 45.5L115.5 44L120 34Z" fill="url(#g_arena_cup)"/>
      <!-- Quiz bars -->
      <rect x="44" y="42" width="26" height="8" rx="4" fill="#1E293B" stroke="#60A5FA" stroke-opacity="0.45"/>
      <rect x="170" y="64" width="28" height="8" rx="4" fill="#1E293B" stroke="#A78BFA" stroke-opacity="0.45"/>
    </svg>
    """,
    "flashcard_studio": """
    <svg class="cm-illus-svg" viewBox="0 0 240 116" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <radialGradient id="g_fc_glow" cx="50%" cy="50%" r="54%">
          <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.32"/>
          <stop offset="100%" stop-color="#0B1124" stop-opacity="0"/>
        </radialGradient>
        <linearGradient id="g_fc_front" x1="74" y1="26" x2="174" y2="90" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#1E293B"/>
          <stop offset="100%" stop-color="#0F172A"/>
        </linearGradient>
      </defs>
      <ellipse cx="120" cy="58" rx="90" ry="44" fill="url(#g_fc_glow)"/>
      <!-- Back card -->
      <rect x="58" y="24" width="104" height="62" rx="12" transform="rotate(-7 58 24)" fill="#172554" stroke="#60A5FA" stroke-opacity="0.4"/>
      <!-- Front card -->
      <rect x="74" y="28" width="108" height="64" rx="13" fill="url(#g_fc_front)" stroke="#38BDF8" stroke-opacity="0.65" stroke-width="1.5"/>
      <rect x="90" y="44" width="46" height="6" rx="3" fill="#67E8F9"/>
      <rect x="90" y="58" width="74" height="4.5" rx="2.25" fill="#94A3B8" fill-opacity="0.6"/>
      <rect x="90" y="68" width="56" height="4.5" rx="2.25" fill="#94A3B8" fill-opacity="0.4"/>
      <!-- Flip arrow -->
      <circle cx="164" cy="43" r="8" fill="#0EA5E9" fill-opacity="0.25" stroke="#38BDF8"/>
      <path d="M161 43H167M165 40.5L167.5 43L165 45.5" stroke="#BAE6FD" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
    """,
    "study_planner": """
    <svg class="cm-illus-svg" viewBox="0 0 240 116" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <radialGradient id="g_plan_glow" cx="50%" cy="50%" r="54%">
          <stop offset="0%" stop-color="#6366F1" stop-opacity="0.35"/>
          <stop offset="100%" stop-color="#0B1124" stop-opacity="0"/>
        </radialGradient>
      </defs>
      <ellipse cx="120" cy="58" rx="90" ry="44" fill="url(#g_plan_glow)"/>
      <rect x="64" y="20" width="112" height="78" rx="13" fill="#131C36" stroke="#818CF8" stroke-opacity="0.55" stroke-width="1.4"/>
      <rect x="64" y="20" width="112" height="20" rx="13" fill="#1E2B4D"/>
      <circle cx="84" cy="30" r="3.5" fill="#60A5FA"/>
      <circle cx="156" cy="30" r="3.5" fill="#A78BFA"/>
      <!-- Schedule blocks -->
      <rect x="78" y="50" width="40" height="12" rx="4" fill="#3B82F6" fill-opacity="0.38" stroke="#60A5FA"/>
      <rect x="124" y="50" width="38" height="12" rx="4" fill="#1E293B" stroke="#475569"/>
      <rect x="78" y="68" width="26" height="12" rx="4" fill="#1E293B" stroke="#475569"/>
      <rect x="110" y="68" width="52" height="12" rx="4" fill="#8B5CF6" fill-opacity="0.35" stroke="#A78BFA"/>
    </svg>
    """,
    "learning_progress": """
    <svg class="cm-illus-svg" viewBox="0 0 240 116" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <radialGradient id="g_prog_glow" cx="50%" cy="50%" r="54%">
          <stop offset="0%" stop-color="#3B82F6" stop-opacity="0.34"/>
          <stop offset="100%" stop-color="#0B1124" stop-opacity="0"/>
        </radialGradient>
        <linearGradient id="g_prog_line" x1="56" y1="84" x2="184" y2="28" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#3B82F6"/>
          <stop offset="100%" stop-color="#A78BFA"/>
        </linearGradient>
      </defs>
      <ellipse cx="120" cy="58" rx="90" ry="44" fill="url(#g_prog_glow)"/>
      <rect x="56" y="20" width="128" height="78" rx="13" fill="#111932" stroke="#60A5FA" stroke-opacity="0.45" stroke-width="1.3"/>
      <!-- Bars -->
      <rect x="74" y="66" width="14" height="20" rx="4" fill="#1D4ED8" fill-opacity="0.55"/>
      <rect x="98" y="54" width="14" height="32" rx="4" fill="#3B82F6" fill-opacity="0.7"/>
      <rect x="122" y="44" width="14" height="42" rx="4" fill="#6366F1" fill-opacity="0.8"/>
      <rect x="146" y="34" width="14" height="52" rx="4" fill="#8B5CF6" fill-opacity="0.9"/>
      <!-- Rising trend line -->
      <path d="M74 60L104 48L128 38L162 26" stroke="url(#g_prog_line)" stroke-width="2.5" stroke-linecap="round"/>
      <circle cx="162" cy="26" r="4" fill="#C4B5FD"/>
    </svg>
    """,
}
