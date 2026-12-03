"""
CampusMind AI — UI Components
=============================

Dark-mode EdTech SaaS design system, animated hero section, custom
illustrated feature cards, Continue Learning, Study Progress (real data only),
Recent Documents, and dark-themed citation cards.
"""

from datetime import datetime
import html
from pathlib import Path
import streamlit as st

from ui.illustrations import get_feature_illustration


def apply_custom_css() -> None:
    """Inject the CampusMind AI dark-mode SaaS design system CSS."""
    st.html(
        """
        <style>
        /* ── Keyframes ───────────────────────────────────────────── */
        @keyframes cmFloatGlow {
            0%, 100% { transform: translate3d(0, 0, 0) scale(1); opacity: 0.85; }
            50% { transform: translate3d(12px, -8px, 0) scale(1.06); opacity: 1; }
        }

        @keyframes cmOrbitDrift {
            0%, 100% { transform: rotate(-24deg) translateY(0); }
            50% { transform: rotate(-20deg) translateY(-8px); }
        }

        /* ── Ambient Canvas & Layout ─────────────────────────────── */
        .stApp {
            background:
                radial-gradient(900px 540px at 6% 0%, rgba(37, 99, 235, 0.19), transparent 62%),
                radial-gradient(900px 560px at 96% 8%, rgba(124, 58, 237, 0.16), transparent 58%),
                linear-gradient(180deg, #080C19 0%, #0A1020 52%, #080C19 100%);
        }

        [data-testid="stAppViewContainer"] > .main .block-container {
            max-width: 1360px;
        }

        /* ── Sidebar Brand Lockup ────────────────────────────────── */
        .cm-sidebar-brand {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 12px 14px;
            border-radius: 14px;
            background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(139, 92, 246, 0.13));
            border: 1px solid rgba(96, 165, 250, 0.24);
            margin-bottom: 12px;
        }

        .cm-logo-mark {
            width: 40px;
            height: 40px;
            border-radius: 11px;
            display: flex;
            align-items: center;
            justify-content: center;
            background: linear-gradient(135deg, #3B82F6 0%, #8B5CF6 100%);
            box-shadow: 0 6px 18px rgba(59, 130, 246, 0.35);
            flex-shrink: 0;
        }

        .cm-brand-text {
            display: flex;
            flex-direction: column;
            line-height: 1.15;
        }

        .cm-brand-name {
            font-size: 1.05rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: #F8FAFC;
        }

        .cm-brand-sub {
            font-size: 0.71rem;
            font-weight: 600;
            letter-spacing: 0.07em;
            text-transform: uppercase;
            color: #93C5FD;
            margin-top: 2px;
        }

        .cm-nav-label {
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: #64748B;
            margin: 14px 0 8px 2px;
        }

        /* ── Hero Section ────────────────────────────────────────── */
        .cm-hero {
            position: relative;
            padding: 2.8rem 3rem;
            border-radius: 30px;
            background:
                linear-gradient(125deg, rgba(15, 25, 52, 0.98) 0%, rgba(11, 17, 36, 0.97) 52%, rgba(22, 16, 48, 0.97) 100%);
            border: 1px solid rgba(129, 158, 255, 0.24);
            box-shadow:
                0 30px 90px rgba(2, 6, 23, 0.62),
                inset 0 1px 0 rgba(255, 255, 255, 0.09);
            margin: 0.35rem 0 1.5rem;
            overflow: hidden;
            isolation: isolate;
        }

        .cm-hero::before {
            content: "";
            position: absolute;
            top: -180px;
            right: 12%;
            width: 480px;
            height: 480px;
            border-radius: 50%;
            background: radial-gradient(circle, rgba(93, 92, 255, 0.24) 0%, rgba(56, 103, 255, 0.1) 34%, transparent 70%);
            filter: blur(8px);
            animation: cmFloatGlow 10s ease-in-out infinite;
            pointer-events: none;
            z-index: -1;
        }

        .cm-hero::after {
            content: "";
            position: absolute;
            inset: 0;
            background-image: linear-gradient(rgba(148, 163, 184, 0.035) 1px, transparent 1px), linear-gradient(90deg, rgba(148, 163, 184, 0.035) 1px, transparent 1px);
            background-size: 42px 42px;
            mask-image: linear-gradient(90deg, black, transparent 75%);
            pointer-events: none;
            z-index: -1;
        }

        .cm-hero-grid {
            display: grid;
            grid-template-columns: minmax(0, 1.2fr) minmax(280px, 0.8fr);
            align-items: center;
            gap: clamp(1.5rem, 4vw, 4.5rem);
            position: relative;
            z-index: 1;
        }

        .cm-hero-top-row {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: flex-start;
            gap: 10px;
            margin-bottom: 1.45rem;
        }

        .cm-hero-pill {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 7px 13px;
            border-radius: 999px;
            background: rgba(30, 64, 175, 0.2);
            border: 1px solid rgba(96, 165, 250, 0.3);
            color: #BFDBFE;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.075em;
            text-transform: uppercase;
        }

        .cm-hero-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #34D399;
            box-shadow: 0 0 14px rgba(52, 211, 153, 0.78);
        }

        .cm-welcome-text {
            display: block;
            margin-bottom: 0.7rem;
            color: #A5B4FC;
            font-size: 0.9rem;
            font-weight: 600;
            letter-spacing: 0.02em;
        }

        .cm-hero-title {
            max-width: 740px;
            font-size: clamp(2.55rem, 5vw, 4.35rem);
            font-weight: 800;
            letter-spacing: -0.065em;
            line-height: 1.015;
            margin: 0 0 1rem;
            color: #F8FAFF;
        }

        .cm-hero-gradient {
            background: linear-gradient(100deg, #72C7FF 2%, #8B9CFF 42%, #D7A5FF 88%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }

        .cm-hero-subtitle {
            color: #A8B4CC;
            font-size: 1.03rem;
            line-height: 1.72;
            max-width: 600px;
            margin: 0 0 1.65rem;
        }

        .cm-hero-stats {
            display: flex;
            flex-wrap: wrap;
            gap: 9px;
        }

        .cm-stat-chip {
            display: inline-flex;
            align-items: center;
            gap: 7px;
            padding: 8px 12px;
            border-radius: 12px;
            background: rgba(7, 13, 30, 0.62);
            border: 1px solid rgba(148, 163, 184, 0.16);
            color: #C8D2E5;
            font-size: 0.78rem;
            font-weight: 500;
            backdrop-filter: blur(12px);
        }

        .cm-stat-chip strong {
            color: #F8FAFC;
            font-weight: 700;
        }

        .cm-stat-accent {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #60A5FA;
            box-shadow: 0 0 12px rgba(96, 165, 250, 0.8);
        }

        .cm-stat-accent-purple {
            background: #A78BFA;
        }

        .cm-stat-accent-cyan {
            background: #22D3EE;
        }

        .cm-hero-visual {
            position: relative;
            display: grid;
            place-items: center;
            min-height: 330px;
            isolation: isolate;
        }

        .cm-hero-orbit {
            position: absolute;
            width: min(100%, 390px);
            aspect-ratio: 1;
            border: 1px solid rgba(129, 140, 248, 0.2);
            border-radius: 50%;
            background: radial-gradient(circle, rgba(59, 130, 246, 0.1), transparent 68%);
            box-shadow: inset 0 0 55px rgba(99, 102, 241, 0.08), 0 0 70px rgba(59, 130, 246, 0.08);
        }

        .cm-hero-orbit::before,
        .cm-hero-orbit::after {
            content: "";
            position: absolute;
            inset: 16%;
            border: 1px solid rgba(96, 165, 250, 0.24);
            border-radius: 50%;
            transform: rotate(38deg) scaleX(0.55);
        }

        .cm-hero-orbit::after {
            transform: rotate(-38deg) scaleX(0.55);
            border-color: rgba(192, 132, 252, 0.24);
        }

        .cm-hero-orbit-ring {
            position: absolute;
            width: min(82%, 320px);
            aspect-ratio: 1;
            border: 1px dashed rgba(125, 167, 255, 0.25);
            border-radius: 50%;
            animation: cmOrbitDrift 12s ease-in-out infinite;
        }

        .cm-hero-orb {
            position: relative;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            width: 158px;
            height: 158px;
            border-radius: 50%;
            background:
                radial-gradient(circle at 34% 26%, rgba(147, 197, 253, 0.35), transparent 30%),
                radial-gradient(circle at 65% 70%, rgba(139, 92, 246, 0.42), transparent 48%),
                linear-gradient(145deg, rgba(31, 58, 116, 0.9), rgba(15, 21, 48, 0.98) 65%);
            border: 1px solid rgba(165, 180, 252, 0.44);
            box-shadow:
                0 0 40px rgba(59, 130, 246, 0.34),
                0 0 105px rgba(124, 58, 237, 0.24),
                inset 0 1px 12px rgba(255, 255, 255, 0.2);
            transform: rotate(-8deg);
        }

        .cm-hero-orb::before {
            content: "";
            position: absolute;
            inset: 10px;
            border: 1px solid rgba(191, 219, 254, 0.18);
            border-radius: 50%;
        }

        .cm-hero-orb-mark {
            color: #BFDBFE;
            font-size: 0.69rem;
            font-weight: 700;
            letter-spacing: 0.24em;
            text-transform: uppercase;
        }

        .cm-hero-orb strong {
            margin-top: 1px;
            color: #FFFFFF;
            font-size: 2.7rem;
            font-weight: 800;
            letter-spacing: -0.09em;
            text-shadow: 0 0 24px rgba(147, 197, 253, 0.66);
        }

        .cm-hero-orb-caption {
            color: #C4B5FD;
            font-size: 0.64rem;
            font-weight: 700;
            letter-spacing: 0.12em;
            text-transform: uppercase;
        }

        .cm-hero-node {
            position: absolute;
            width: 9px;
            height: 9px;
            border-radius: 50%;
            background: #7DD3FC;
            box-shadow: 0 0 18px rgba(96, 165, 250, 0.95);
        }

        .cm-hero-node-one { top: 17%; left: 23%; }
        .cm-hero-node-two { top: 31%; right: 12%; background: #C4B5FD; box-shadow: 0 0 18px rgba(167, 139, 250, 0.95); }
        .cm-hero-node-three { bottom: 21%; left: 17%; width: 6px; height: 6px; }

        .cm-hero-data-card {
            position: absolute;
            right: 0;
            bottom: 5%;
            width: min(100%, 290px);
            padding: 15px 17px;
            border: 1px solid rgba(148, 163, 184, 0.2);
            border-radius: 17px;
            background: linear-gradient(145deg, rgba(17, 27, 55, 0.9), rgba(10, 16, 34, 0.92));
            box-shadow: 0 18px 42px rgba(2, 6, 23, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.07);
            backdrop-filter: blur(18px);
        }

        .cm-hero-data-label {
            display: block;
            margin-bottom: 5px;
            color: #94A3B8;
            font-size: 0.65rem;
            font-weight: 700;
            letter-spacing: 0.12em;
            text-transform: uppercase;
        }

        .cm-hero-data-card strong {
            display: block;
            color: #F8FAFC;
            font-size: 0.91rem;
            font-weight: 700;
        }

        /* ── Search Panel Container ──────────────────────────────── */
        .st-key-home_search_card {
            background: linear-gradient(135deg, rgba(15, 25, 49, 0.97), rgba(11, 17, 34, 0.98));
            border: 1px solid rgba(96, 165, 250, 0.24);
            border-radius: 22px;
            padding: 1.2rem 1.35rem;
            box-shadow: 0 18px 44px rgba(2, 6, 23, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.045);
            transition: border-color 0.25s ease, box-shadow 0.25s ease, transform 0.25s ease;
        }

        .st-key-home_search_card:hover,
        .st-key-home_search_card:focus-within {
            border-color: rgba(139, 92, 246, 0.48);
            box-shadow: 0 20px 50px rgba(59, 130, 246, 0.14), 0 0 30px rgba(139, 92, 246, 0.08);
        }

        /* ── Section Headings ────────────────────────────────────── */
        .cm-section-head {
            display: flex;
            flex-wrap: wrap;
            align-items: baseline;
            justify-content: space-between;
            gap: 8px;
            margin: 2.25rem 0 0.95rem;
        }

        .cm-section-title {
            font-size: 1.38rem;
            font-weight: 750;
            letter-spacing: -0.035em;
            color: #F1F5FB;
            margin: 0;
        }

        .cm-section-caption {
            font-size: 0.82rem;
            color: #8290AA;
        }

        /* ── Illustrated Feature Cards ───────────────────────────── */
        .cm-feature-card {
            position: relative;
            border-radius: 22px;
            padding: 1px;
            background: linear-gradient(145deg, rgba(96, 165, 250, 0.27), rgba(139, 92, 246, 0.19), rgba(30, 41, 59, 0.45));
            box-shadow: 0 14px 34px rgba(2, 6, 23, 0.48);
            transition: transform 0.32s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.32s ease, background 0.32s ease;
            margin-bottom: 0.7rem;
        }

        .cm-feature-card:hover {
            transform: translateY(-6px);
            background: linear-gradient(145deg, rgba(96, 165, 250, 0.72), rgba(167, 139, 250, 0.62), rgba(59, 130, 246, 0.4));
            box-shadow:
                0 24px 48px rgba(15, 23, 42, 0.76),
                0 0 32px rgba(59, 130, 246, 0.22);
        }

        .cm-feature-inner {
            border-radius: 21px;
            background: linear-gradient(165deg, #121B34 0%, #0C1224 100%);
            padding: 0.9rem 0.95rem 1.1rem;
            min-height: 270px;
            display: flex;
            flex-direction: column;
        }

        .cm-illus-wrap {
            width: 100%;
            height: 138px;
            border-radius: 16px;
            background: linear-gradient(145deg, rgba(21, 34, 67, 0.86), rgba(9, 13, 26, 0.95));
            border: 1px solid rgba(148, 163, 184, 0.15);
            display: flex;
            align-items: center;
            justify-content: center;
            overflow: hidden;
            margin-bottom: 1rem;
        }

        .cm-illus-svg {
            width: 100%;
            height: 134px;
            display: block;
            transition: transform 0.32s cubic-bezier(0.22, 1, 0.36, 1);
        }

        .cm-feature-card:hover .cm-illus-svg {
            transform: scale(1.045);
        }

        .cm-card-header-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            margin-bottom: 0.45rem;
        }

        .cm-feature-title {
            font-size: 1.02rem;
            font-weight: 700;
            color: #F8FAFC;
            margin: 0;
        }

        .cm-feature-desc {
            font-size: 0.83rem;
            line-height: 1.58;
            color: #A1AEC4;
            margin: 0;
        }

        .st-key-feature_card_ask_notes,
        .st-key-feature_card_exam_prep,
        .st-key-feature_card_smart_notes,
        .st-key-feature_card_subject_library {
            position: relative;
            display: flex;
            flex-direction: column;
            gap: 0.45rem;
            min-height: 425px;
            padding: 0.8rem;
            overflow: hidden;
            isolation: isolate;
            border: 1px solid rgba(129, 158, 255, 0.2);
            border-radius: 24px;
            background:
                radial-gradient(ellipse at 50% 20%, rgba(37, 99, 235, 0.13), transparent 54%),
                linear-gradient(158deg, rgba(18, 27, 53, 0.96), rgba(10, 15, 31, 0.98));
            box-shadow:
                0 17px 38px rgba(2, 6, 23, 0.46),
                inset 0 1px 0 rgba(255, 255, 255, 0.06);
            transition: transform 0.32s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.32s ease, box-shadow 0.32s ease;
        }

        .st-key-feature_card_ask_notes::before,
        .st-key-feature_card_exam_prep::before,
        .st-key-feature_card_smart_notes::before,
        .st-key-feature_card_subject_library::before {
            content: "";
            position: absolute;
            inset: 0;
            opacity: 0;
            background: radial-gradient(ellipse at 50% 5%, rgba(129, 140, 248, 0.15), transparent 64%);
            transition: opacity 0.32s ease;
            pointer-events: none;
            z-index: -1;
        }

        .st-key-feature_card_ask_notes:hover,
        .st-key-feature_card_exam_prep:hover,
        .st-key-feature_card_smart_notes:hover,
        .st-key-feature_card_subject_library:hover {
            transform: translateY(-7px);
            border-color: rgba(129, 170, 255, 0.57);
            box-shadow:
                0 25px 55px rgba(2, 6, 23, 0.55),
                0 0 32px rgba(59, 130, 246, 0.15),
                inset 0 1px 0 rgba(255, 255, 255, 0.1);
        }

        .st-key-feature_card_ask_notes:hover::before,
        .st-key-feature_card_exam_prep:hover::before,
        .st-key-feature_card_smart_notes:hover::before,
        .st-key-feature_card_subject_library:hover::before {
            opacity: 1;
        }

        .st-key-feature_card_ask_notes img,
        .st-key-feature_card_exam_prep img,
        .st-key-feature_card_smart_notes img,
        .st-key-feature_card_subject_library img {
            display: block;
            width: 100%;
            height: 244px;
            object-fit: cover;
            object-position: center;
            border-radius: 17px;
            filter: drop-shadow(0 13px 22px rgba(30, 64, 175, 0.18));
            transition: transform 0.4s cubic-bezier(0.22, 1, 0.36, 1), filter 0.4s ease;
        }

        .st-key-feature_card_ask_notes:hover img,
        .st-key-feature_card_exam_prep:hover img,
        .st-key-feature_card_smart_notes:hover img,
        .st-key-feature_card_subject_library:hover img {
            transform: scale(1.055);
            filter: drop-shadow(0 16px 28px rgba(99, 102, 241, 0.28));
        }

        .cm-photo-card-copy {
            position: relative;
            flex: 1;
            padding: 0.25rem 0.35rem 0.25rem;
        }

        .cm-photo-card-copy .cm-feature-title {
            font-size: 1.04rem;
            letter-spacing: -0.02em;
        }

        .cm-photo-card-copy .cm-feature-desc {
            font-size: 0.81rem;
            line-height: 1.55;
        }

        .st-key-card_ask_notes,
        .st-key-card_exam_prep,
        .st-key-card_smart_notes,
        .st-key-card_library {
            margin-top: 0.8rem;
        }

        .st-key-card_ask_notes button,
        .st-key-card_exam_prep button,
        .st-key-card_smart_notes button,
        .st-key-card_library button {
            min-height: 44px;
            border: 1px solid rgba(115, 151, 255, 0.32);
            border-radius: 13px;
            background: linear-gradient(105deg, rgba(37, 99, 235, 0.2), rgba(124, 58, 237, 0.17));
            color: #EAF1FF;
            box-shadow: 0 7px 18px rgba(2, 6, 23, 0.24);
            transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
        }

        .st-key-card_ask_notes button:hover,
        .st-key-card_exam_prep button:hover,
        .st-key-card_smart_notes button:hover,
        .st-key-card_library button:hover {
            transform: translateY(-2px);
            border-color: rgba(147, 197, 253, 0.7);
            box-shadow: 0 10px 24px rgba(37, 99, 235, 0.2);
        }

        .cm-pill-live {
            padding: 2px 8px;
            border-radius: 999px;
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            background: rgba(59, 130, 246, 0.16);
            border: 1px solid rgba(96, 165, 250, 0.38);
            color: #93C5FD;
            flex-shrink: 0;
        }

        .cm-pill-soon {
            padding: 2px 8px;
            border-radius: 999px;
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            background: rgba(139, 92, 246, 0.15);
            border: 1px solid rgba(167, 139, 250, 0.35);
            color: #C4B5FD;
            flex-shrink: 0;
        }

        /* ── Continue Learning & Progress Cards ──────────────────── */
        .cm-continue-card {
            display: flex;
            flex-direction: column;
            gap: 8px;
            padding: 1.15rem 1.25rem;
            border-radius: 16px;
            background: linear-gradient(135deg, rgba(20, 30, 58, 0.92), rgba(13, 19, 38, 0.96));
            border: 1px solid rgba(96, 165, 250, 0.24);
            box-shadow: 0 12px 30px rgba(2, 6, 23, 0.42);
            margin-bottom: 0.55rem;
        }

        .cm-continue-kicker {
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #60A5FA;
        }

        .cm-continue-title {
            font-size: 1rem;
            font-weight: 700;
            color: #F8FAFC;
            margin: 0;
            line-height: 1.35;
        }

        .cm-continue-meta {
            font-size: 0.84rem;
            color: #94A3B8;
            line-height: 1.45;
        }

        .cm-progress-card {
            padding: 1.15rem 1.25rem;
            border-radius: 16px;
            background: linear-gradient(160deg, rgba(17, 24, 45, 0.92), rgba(12, 18, 36, 0.96));
            border: 1px solid rgba(167, 139, 250, 0.24);
            box-shadow: 0 12px 30px rgba(2, 6, 23, 0.42);
        }

        .cm-progress-top {
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            gap: 12px;
            margin-bottom: 10px;
        }

        .cm-progress-track {
            width: 100%;
            height: 8px;
            border-radius: 999px;
            background: rgba(30, 41, 59, 0.9);
            overflow: hidden;
            margin: 8px 0 12px;
        }

        .cm-progress-fill {
            height: 100%;
            border-radius: 999px;
            background: linear-gradient(90deg, #3B82F6 0%, #8B5CF6 100%);
        }

        .cm-progress-metrics {
            display: flex;
            flex-wrap: wrap;
            gap: 14px;
            font-size: 0.82rem;
            color: #CBD5E1;
        }

        .cm-progress-metrics strong {
            color: #F8FAFC;
        }

        /* ── Recent Document Cards ───────────────────────────────── */
        .cm-doc-card {
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 12px;
            padding: 1rem 1.1rem;
            border-radius: 14px;
            background: rgba(17, 24, 45, 0.88);
            border: 1px solid rgba(148, 163, 184, 0.14);
            transition: transform 0.22s ease, border-color 0.22s ease, background 0.22s ease;
            margin-bottom: 0.55rem;
        }

        .cm-doc-card:hover {
            transform: translateY(-2px);
            border-color: rgba(96, 165, 250, 0.42);
            background: rgba(21, 30, 56, 0.96);
        }

        .cm-doc-meta {
            min-width: 0;
        }

        .cm-doc-name {
            font-size: 0.92rem;
            font-weight: 600;
            color: #F1F5F9;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            margin-bottom: 4px;
        }

        .cm-doc-stats {
            font-size: 0.79rem;
            color: #94A3B8;
        }

        .cm-doc-badge {
            flex-shrink: 0;
            padding: 3px 9px;
            border-radius: 999px;
            font-size: 0.71rem;
            font-weight: 600;
            background: rgba(59, 130, 246, 0.14);
            border: 1px solid rgba(96, 165, 250, 0.3);
            color: #93C5FD;
        }

        .cm-empty-docs {
            text-align: center;
            padding: 2rem 1.5rem;
            border-radius: 16px;
            background: rgba(15, 23, 42, 0.65);
            border: 1px dashed rgba(96, 165, 250, 0.28);
            color: #94A3B8;
        }

        .cm-empty-docs h4 {
            color: #E2E8F0;
            margin: 0 0 0.4rem 0;
            font-size: 1rem;
        }

        .cm-empty-docs p {
            margin: 0;
            font-size: 0.88rem;
            line-height: 1.5;
        }

        /* ── Sidebar Document Items & Citations (Dark Mode) ──────── */
        .doc-item {
            background: rgba(17, 24, 45, 0.9);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 10px;
            padding: 9px 12px;
            margin-bottom: 6px;
            color: #E2E8F0;
            transition: border-color 0.2s ease;
        }

        .doc-item:hover {
            border-color: rgba(96, 165, 250, 0.4);
        }

        .doc-item strong {
            color: #F8FAFC;
            font-size: 0.86rem;
            word-break: break-word;
        }

        .doc-item small {
            color: #94A3B8;
            font-size: 0.75rem;
        }

        .source-card {
            background: rgba(15, 23, 42, 0.88);
            border-left: 3px solid #3B82F6;
            border-top: 1px solid rgba(148, 163, 184, 0.12);
            border-right: 1px solid rgba(148, 163, 184, 0.12);
            border-bottom: 1px solid rgba(148, 163, 184, 0.12);
            padding: 10px 14px;
            margin: 6px 0;
            border-radius: 0 10px 10px 0;
            font-size: 0.85em;
            color: #E2E8F0;
        }

        .source-card strong {
            color: #93C5FD;
        }

        .source-card .preview {
            color: #94A3B8;
            margin-top: 4px;
            font-style: italic;
        }

        /* ── Responsive & Accessibility ──────────────────────────── */
        @media (max-width: 1000px) {
            .cm-hero-grid {
                grid-template-columns: minmax(0, 1fr);
                gap: 0.75rem;
            }
            .cm-hero-visual {
                min-height: 270px;
            }
            .cm-hero-orbit {
                width: min(72%, 300px);
            }
            .cm-hero-orbit-ring {
                width: min(62%, 250px);
            }
            .cm-hero-data-card {
                right: 8%;
                bottom: 0;
            }
        }

        @media (max-width: 768px) {
            .cm-hero {
                padding: 1.6rem 1.35rem 1.4rem;
                border-radius: 23px;
            }
            .cm-hero-title {
                font-size: clamp(2.2rem, 10vw, 3.3rem);
            }
            .cm-hero-visual {
                min-height: 280px;
            }
            .cm-hero-orb {
                width: 130px;
                height: 130px;
            }
            .cm-hero-data-card {
                right: 0;
                bottom: -0.15rem;
                width: min(82%, 280px);
            }
            .cm-section-head {
                margin-top: 1.8rem;
            }
            .cm-feature-inner {
                min-height: auto;
            }
            .st-key-feature_card_ask_notes,
            .st-key-feature_card_exam_prep,
            .st-key-feature_card_smart_notes,
            .st-key-feature_card_subject_library {
                min-height: 0;
            }
            .st-key-feature_card_ask_notes img,
            .st-key-feature_card_exam_prep img,
            .st-key-feature_card_smart_notes img,
            .st-key-feature_card_subject_library img {
                height: 205px;
                object-fit: contain;
            }
        }

        @media (prefers-reduced-motion: reduce) {
            .cm-hero::before,
            .cm-hero::after,
            .cm-hero-dot,
            .cm-hero-gradient {
                animation: none !important;
            }
            .cm-hero-orbit-ring {
                animation: none !important;
            }
            .cm-feature-card,
            .cm-illus-svg,
            .cm-doc-card,
            .st-key-feature_card_ask_notes,
            .st-key-feature_card_exam_prep,
            .st-key-feature_card_smart_notes,
            .st-key-feature_card_subject_library,
            .st-key-feature_card_ask_notes img,
            .st-key-feature_card_exam_prep img,
            .st-key-feature_card_smart_notes img,
            .st-key-feature_card_subject_library img {
                transition: none !important;
            }
        }
        </style>
        """,
    )


def _get_personalized_welcome(total_docs: int) -> str:
    """Return a genuine time-of-day personalized welcome line."""
    hour = datetime.now().hour
    if hour < 12:
        greeting = "Good morning"
    elif hour < 17:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"

    if total_docs > 0:
        noun = "PDF" if total_docs == 1 else "PDFs"
        return f"{greeting}, Scholar — {total_docs} study {noun} ready"
    return f"{greeting}, Scholar — ready to build your library"


def render_sidebar_brand() -> None:
    """Render the CampusMind AI logo lockup inside the sidebar."""
    st.html(
        """
        <div class="cm-sidebar-brand">
            <div class="cm-logo-mark" aria-hidden="true">
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none"
                     xmlns="http://www.w3.org/2000/svg">
                    <path d="M12 3L2 8L12 13L22 8L12 3Z"
                          stroke="#FFFFFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                    <path d="M6 10.5V16C6 18.2 8.7 20 12 20C15.3 20 18 18.2 18 16V10.5"
                          stroke="#E0E7FF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
                    <circle cx="19.5" cy="14.5" r="1.5" fill="#93C5FD"/>
                </svg>
            </div>
            <div class="cm-brand-text">
                <span class="cm-brand-name">CampusMind AI</span>
                <span class="cm-brand-sub">Study Copilot</span>
            </div>
        </div>
        """,
    )


def render_hero_section(
    total_docs: int,
    total_chunks: int,
    total_messages: int,
) -> None:
    """Render the animated CampusMind AI hero banner with welcome message & live stats."""
    doc_word = "document" if total_docs == 1 else "documents"
    welcome_line = html.escape(_get_personalized_welcome(total_docs))
    st.html(
        f"""
        <section class="cm-hero">
            <div class="cm-hero-grid">
                <div class="cm-hero-copy">
                    <div class="cm-hero-top-row">
                        <div class="cm-hero-pill">
                            <span class="cm-hero-dot"></span>
                            <span>CampusMind AI · Grounded academic intelligence</span>
                        </div>
                    </div>
                    <span class="cm-welcome-text">{welcome_line}</span>
                    <h1 class="cm-hero-title">
                        Your campus.<br>
                        Your knowledge.<br>
                        <span class="cm-hero-gradient">Your AI.</span>
                    </h1>
                    <p class="cm-hero-subtitle">
                        A smarter way to learn from your own lecture notes, syllabi, and campus PDFs.
                        Get clear answers grounded in your materials, with exact page citations.
                    </p>
                    <div class="cm-hero-stats">
                        <div class="cm-stat-chip">
                            <span class="cm-stat-accent"></span>
                            <span><strong>{total_docs}</strong> {doc_word} indexed</span>
                        </div>
                        <div class="cm-stat-chip">
                            <span class="cm-stat-accent cm-stat-accent-purple"></span>
                            <span><strong>{total_chunks}</strong> knowledge chunks</span>
                        </div>
                        <div class="cm-stat-chip">
                            <span class="cm-stat-accent cm-stat-accent-cyan"></span>
                            <span><strong>{total_messages}</strong> chat messages</span>
                        </div>
                    </div>
                </div>
                <div class="cm-hero-visual" aria-hidden="true">
                    <div class="cm-hero-orbit"></div>
                    <div class="cm-hero-orbit-ring"></div>
                    <span class="cm-hero-node cm-hero-node-one"></span>
                    <span class="cm-hero-node cm-hero-node-two"></span>
                    <span class="cm-hero-node cm-hero-node-three"></span>
                    <div class="cm-hero-orb">
                        <span class="cm-hero-orb-mark">CampusMind</span>
                        <strong>AI</strong>
                        <span class="cm-hero-orb-caption">study copilot</span>
                    </div>
                    <div class="cm-hero-data-card">
                        <span class="cm-hero-data-label">Your knowledge base</span>
                        <strong>{total_docs} {doc_word} indexed · {total_chunks} chunks</strong>
                    </div>
                </div>
            </div>
        </section>
        """,
    )


def render_illustrated_feature_card(
    illustration_key: str,
    title: str,
    description: str,
    status_label: str | None = None,
    is_coming_soon: bool = False,
    image_path: Path | None = None,
    image_alt: str | None = None,
) -> None:
    """Render a feature card with either a local hero image or a custom SVG."""
    safe_title = html.escape(title)
    safe_desc = html.escape(description)

    badge_html = ""
    if status_label:
        pill_cls = "cm-pill-soon" if is_coming_soon else "cm-pill-live"
        badge_html = f'<span class="{pill_cls}">{html.escape(status_label)}</span>'

    if image_path is not None:
        with st.container(key=f"feature_card_{illustration_key}"):
            st.image(
                str(image_path),
                alt=image_alt or title,
                width="stretch",
            )
            st.html(
                f"""
                <div class="cm-photo-card-copy">
                    <div class="cm-card-header-row">
                        <h3 class="cm-feature-title">{safe_title}</h3>
                        {badge_html}
                    </div>
                    <p class="cm-feature-desc">{safe_desc}</p>
                </div>
                """,
            )
        return

    svg_markup = get_feature_illustration(illustration_key)
    st.html(
        f"""
        <div class="cm-feature-card">
            <div class="cm-feature-inner">
                <div class="cm-illus-wrap">
                    {svg_markup}
                </div>
                <div class="cm-card-header-row">
                    <h3 class="cm-feature-title">{safe_title}</h3>
                    {badge_html}
                </div>
                <p class="cm-feature-desc">{safe_desc}</p>
            </div>
        </div>
        """,
    )


def render_feature_card(
    icon_svg: str,
    accent_class: str,
    title: str,
    description: str,
) -> None:
    """Backward-compatible wrapper around illustrated feature cards."""
    del icon_svg, accent_class
    key_map = {
        "Ask Your Notes": "ask_notes",
        "Exam Preparation": "exam_prep",
        "Smart Notes": "smart_notes",
        "Subject Library": "subject_library",
    }
    render_illustrated_feature_card(
        illustration_key=key_map.get(title, "ask_notes"),
        title=title,
        description=description,
    )


def compute_real_study_progress(
    docs_info: list[dict],
    chat_history: list[dict],
) -> dict | None:
    """
    Compute real study progress from actual session chat history and ChromaDB docs.

    Returns None when no actual study activity exists yet so no fake progress
    is ever displayed.
    """
    user_messages = [m for m in chat_history if m.get("role") == "user"]
    if not user_messages:
        return None

    indexed_names = {str(d.get("source", "")) for d in docs_info if d.get("source")}
    cited_sources: set[str] = set()
    cited_pages: set[tuple[str, str]] = set()
    recent_sources_order: list[str] = []

    for msg in reversed(chat_history):
        if msg.get("role") != "assistant":
            continue
        for src in msg.get("sources") or []:
            source_name = str(src.get("source", "")).strip()
            page_num = str(src.get("page", "")).strip()
            if not source_name:
                continue
            if not indexed_names or source_name in indexed_names:
                cited_sources.add(source_name)
                if source_name not in recent_sources_order:
                    recent_sources_order.append(source_name)
            if page_num:
                cited_pages.add((source_name, page_num))

    total_docs = len(docs_info)
    explored_docs = len(cited_sources)
    coverage_pct = (
        min(100, round((explored_docs / total_docs) * 100))
        if total_docs > 0
        else 0
    )

    return {
        "questions_asked": len(user_messages),
        "explored_docs": explored_docs,
        "total_docs": total_docs,
        "cited_pages": len(cited_pages),
        "coverage_pct": coverage_pct,
        "last_question": str(user_messages[-1].get("content", "")).strip(),
        "recent_sources": recent_sources_order,
    }


def render_continue_learning_section(
    docs_info: list[dict],
    chat_history: list[dict],
) -> tuple[str | None, str | None]:
    """
    Render the Continue Learning section from real session and ChromaDB state.

    Returns a tuple `(action_type, payload)`:
    - `("resume_chat", None)` to resume existing conversation
    - `("ask_query", query)` to launch chat with a selected PDF
    - `(None, None)` when no action button was pressed
    """
    st.html(
        """
        <div class="cm-section-head">
            <h2 class="cm-section-title">Continue learning</h2>
            <span class="cm-section-caption">Pick up right where you left off</span>
        </div>
        """,
    )

    user_messages = [m for m in chat_history if m.get("role") == "user"]

    if user_messages:
        last_q = str(user_messages[-1].get("content", "")).strip()
        preview_q = last_q if len(last_q) <= 120 else last_q[:117] + "..."
        safe_q = html.escape(preview_q)
        turns = len(user_messages)
        turn_label = "question" if turns == 1 else "questions"

        st.html(
            f"""
            <div class="cm-continue-card">
                <span class="cm-continue-kicker">Active study session · {turns} {turn_label} asked</span>
                <h3 class="cm-continue-title">“{safe_q}”</h3>
                <div class="cm-continue-meta">
                    Continue this conversation in Ask Your Notes with full chat memory and page citations.
                </div>
            </div>
            """,
        )
        if st.button(
            "Resume study session",
            key="home_resume_session_btn",
            icon=":material/play_arrow:",
            type="primary",
            width="content",
        ):
            return ("resume_chat", None)
        return (None, None)

    if docs_info:
        latest_doc = docs_info[0]
        source = str(latest_doc.get("source", "Document.pdf"))
        total_pages = int(latest_doc.get("total_pages", 0))
        chunk_count = int(latest_doc.get("chunk_count", 0))
        safe_source = html.escape(source)

        st.html(
            f"""
            <div class="cm-continue-card">
                <span class="cm-continue-kicker">Ready in your library</span>
                <h3 class="cm-continue-title">{safe_source}</h3>
                <div class="cm-continue-meta">
                    {total_pages} pages · {chunk_count} indexed chunks ready for Q&amp;A, summaries, and exam prep.
                </div>
            </div>
            """,
        )
        if st.button(
            f"Start studying {source}",
            key="home_start_latest_doc_btn",
            icon=":material/auto_stories:",
            type="primary",
            width="content",
        ):
            return ("ask_query", f"Give me a beginner-friendly overview of {source}.")
        return (None, None)

    st.html(
        """
        <div class="cm-empty-docs">
            <h4>Begin your first study session</h4>
            <p>
                Upload a lecture PDF, syllabus, or textbook chapter in the sidebar to start
                building your personalized knowledge workspace.
            </p>
        </div>
        """,
    )
    return (None, None)


def render_study_progress_section(progress_data: dict | None) -> None:
    """Render Study Progress ONLY when real progress data exists."""
    if not progress_data:
        return

    questions = progress_data["questions_asked"]
    explored = progress_data["explored_docs"]
    total_docs = progress_data["total_docs"]
    cited_pages = progress_data["cited_pages"]
    pct = progress_data["coverage_pct"]

    st.html(
        f"""
        <div class="cm-section-head">
            <h2 class="cm-section-title">Study progress</h2>
            <span class="cm-section-caption">Live from your current session</span>
        </div>
        <div class="cm-progress-card">
            <div class="cm-progress-top">
                <span class="cm-continue-kicker">Document coverage</span>
                <strong style="color:#F8FAFC; font-size:0.95rem;">{pct}%</strong>
            </div>
            <div class="cm-progress-track">
                <div class="cm-progress-fill" style="width: {pct}%;"></div>
            </div>
            <div class="cm-progress-metrics">
                <span><strong>{questions}</strong> questions asked</span>
                <span><strong>{explored}/{total_docs}</strong> PDFs cited</span>
                <span><strong>{cited_pages}</strong> page references reviewed</span>
            </div>
        </div>
        """,
    )


def render_recent_documents_section(
    docs_info: list[dict],
    recent_sources: list[str] | None = None,
) -> str | None:
    """
    Render the Recently Accessed Documents section connected to real ChromaDB data.

    Prioritizes documents recently queried or cited in the current session,
    falling back to indexed documents in ChromaDB.
    """
    st.html(
        """
        <div class="cm-section-head">
            <h2 class="cm-section-title">Recently accessed documents</h2>
            <span class="cm-section-caption">Connected to your ChromaDB library</span>
        </div>
        """,
    )

    if not docs_info:
        st.html(
            """
            <div class="cm-empty-docs">
                <h4>No campus documents uploaded yet</h4>
                <p>
                    Upload your course PDFs, syllabi, or lecture slides from the sidebar
                    to unlock AI search, citations, and study tools.
                </p>
            </div>
            """,
        )
        return None

    order_map = {name: idx for idx, name in enumerate(recent_sources or [])}
    sorted_docs = sorted(
        docs_info,
        key=lambda d: order_map.get(str(d.get("source", "")), len(order_map)),
    )
    recent_docs = sorted_docs[:4]

    cols = st.columns(2, gap="medium")
    selected_doc_prompt: str | None = None

    for idx, doc_info in enumerate(recent_docs):
        source = str(doc_info.get("source", "Unknown.pdf"))
        total_pages = int(doc_info.get("total_pages", 0))
        chunk_count = int(doc_info.get("chunk_count", 0))
        doc_hash = str(doc_info.get("doc_hash", idx))
        safe_source = html.escape(source)
        badge_text = "Recently cited" if source in order_map else "Indexed"

        with cols[idx % 2]:
            st.html(
                f"""
                <div class="cm-doc-card">
                    <div class="cm-doc-meta">
                        <div class="cm-doc-name" title="{safe_source}">{safe_source}</div>
                        <div class="cm-doc-stats">{total_pages} pages · {chunk_count} chunks</div>
                    </div>
                    <span class="cm-doc-badge">{badge_text}</span>
                </div>
                """,
            )
            if st.button(
                "Ask about this PDF",
                key=f"home_ask_doc_{doc_hash}",
                icon=":material/chat:",
                width="stretch",
            ):
                selected_doc_prompt = f"Summarize the main points covered in {source}."

    return selected_doc_prompt


def render_header() -> None:
    """Compatibility helper for secondary views."""
    render_hero_section(total_docs=0, total_chunks=0, total_messages=0)


def render_source_citations(sources: list[dict]) -> None:
    """
    Render source citations as styled cards inside an expander.

    Parameters
    ----------
    sources : list[dict]
        Each dict has: source, page, preview.
    """
    if not sources:
        return

    with st.expander(f"Sources ({len(sources)} references)", icon=":material/menu_book:", expanded=False):
        for src in sources:
            safe_source = html.escape(str(src.get("source", "Unknown")))
            safe_page = html.escape(str(src.get("page", "?")))
            safe_preview = html.escape(str(src.get("preview", "")))
            st.html(
                f"""
                <div class="source-card">
                    <strong>{safe_source}</strong> — Page {safe_page}<br>
                    <div class="preview">{safe_preview}</div>
                </div>
                """,
            )


def render_status_badge(text: str, variant: str = "info") -> None:
    """Render a native Streamlit status badge."""
    color_map = {"success": "green", "info": "blue", "warning": "orange"}
    st.badge(text, color=color_map.get(variant, "blue"))


def render_metrics_row(
    total_docs: int,
    total_chunks: int,
    total_messages: int,
) -> None:
    """Render a row of key metrics."""
    col1, col2, col3 = st.columns(3)
    col1.metric("Documents", total_docs, border=True)
    col2.metric("Chunks", total_chunks, border=True)
    col3.metric("Messages", total_messages, border=True)
