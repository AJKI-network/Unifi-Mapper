"""
Standalone Interactive HTML/SVG Network & VLAN Layer Map Generator.
Creates a self-contained HTML application with:
1. Interactive Topology Canvas where every block/node (gateways, switches, APs, clients, and 3D layer cards)
   can be freely dragged and repositioned (with per-layer or global layout persistence and Reset Layout).
2. Top-bar "Login" (Username/Password) button and "API Key" button with interactive modals to connect
   directly to a UniFi OS Console (via built-in local proxy server or direct fetch) and live-reload the map.
3. 3D Isometric Stacked Layer View (with draggable layer planes and blocks).
4. Per-Port VLAN & Blocked VLAN Matrix Inspector across all switches/gateways/APs.
"""

from __future__ import annotations

import html as html_lib
import json
from typing import Any, Dict


def render_html_map(topology: Dict[str, Any], output_path: str) -> None:
    """Writes the standalone interactive HTML map with embedded topology JSON."""
    # Prevent </script> breakout XSS when embedding JSON inside a <script> tag
    json_payload = (
        json.dumps(topology, indent=2)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    safe_site = html_lib.escape(str(topology.get("metadata", {}).get("site", "default")))
    safe_host = html_lib.escape(str(topology.get("metadata", {}).get("host", "Unknown")))

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>UniFi Network &amp; VLAN Layer Map — {safe_site}</title>
  <style>
    :root {{
      --bg-primary: #0b0f19;
      --bg-secondary: #111827;
      --bg-card: #1e293b;
      --bg-card-hover: #263449;
      --border: #334155;
      --text-primary: #f8fafc;
      --text-secondary: #94a3b8;
      --text-muted: #64748b;
      --accent: #3b82f6;
      --success: #10b981;
      --warning: #f59e0b;
      --danger: #ef4444;
    }}

    * {{
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }}

    /* Keep text strictly inside all HTML boxes/cards/pills */
    .sidebar-left, .sidebar-right, .inspector-content,
    .planner-card, .plane-card, .sheet-card, .modal-card,
    .vlan-item, .port-chip, .stat-pill, .cli-preview-box,
    .layer-banner, .vlan-info {{
      min-width: 0;
      overflow-wrap: anywhere;
      word-break: break-word;
    }}

    .plane-card, .planner-card, .sheet-card, .modal-card, .vlan-item, .port-chip {{
      overflow: hidden;
    }}

    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      background-color: var(--bg-primary);
      color: var(--text-primary);
      height: 100vh;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      user-select: none;
    }}

    /* Top Header */
    header {{
      min-height: 62px;
      height: auto;
      background: var(--bg-secondary);
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      padding: 8px 18px;
      flex-shrink: 0;
      z-index: 20;
      gap: 10px 12px;
    }}

    .brand {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}

    .brand-logo {{
      width: 34px;
      height: 34px;
      border-radius: 8px;
      background: linear-gradient(135deg, #2563eb, #06b6d4);
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: 800;
      font-size: 16px;
      color: #fff;
      box-shadow: 0 0 15px rgba(37, 99, 235, 0.4);
    }}

    .brand-title h1 {{
      font-size: 15px;
      font-weight: 700;
      letter-spacing: -0.01em;
    }}

    .brand-title p {{
      font-size: 11px;
      color: var(--text-secondary);
    }}

    .view-tabs {{
      display: flex;
      gap: 5px;
      background: var(--bg-primary);
      padding: 4px;
      border-radius: 8px;
      border: 1px solid var(--border);
      flex-wrap: wrap;
      max-width: 100%;
    }}

    .view-tab {{
      background: transparent;
      color: var(--text-secondary);
      border: none;
      padding: 7px 11px;
      border-radius: 6px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      transition: all 0.15s ease;
    }}

    .view-tab:hover {{
      color: var(--text-primary);
    }}

    .view-tab.active {{
      background: var(--accent);
      color: #fff;
      box-shadow: 0 2px 8px rgba(59, 130, 246, 0.35);
    }}

    .header-right {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}

    .auth-buttons {{
      display: flex;
      align-items: center;
      gap: 8px;
    }}

    .btn-auth {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 7px 13px;
      border-radius: 7px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      border: 1px solid var(--border);
      background: var(--bg-card);
      color: var(--text-primary);
      transition: all 0.15s ease;
    }}

    .btn-auth:hover {{
      background: var(--bg-card-hover);
      border-color: var(--accent);
      transform: translateY(-1px);
    }}

    .btn-auth.btn-login {{
      background: linear-gradient(135deg, #2563eb, #1d4ed8);
      border-color: #3b82f6;
      color: #fff;
    }}

    .btn-auth.btn-login:hover {{
      background: linear-gradient(135deg, #3b82f6, #2563eb);
      box-shadow: 0 0 12px rgba(59, 130, 246, 0.45);
    }}

    .btn-auth.btn-apikey {{
      background: linear-gradient(135deg, #059669, #047857);
      border-color: #10b981;
      color: #fff;
    }}

    .btn-auth.btn-apikey:hover {{
      background: linear-gradient(135deg, #10b981, #059669);
      box-shadow: 0 0 12px rgba(16, 185, 129, 0.45);
    }}

    .btn-auth.btn-provision {{
      background: linear-gradient(135deg, #7c3aed, #6d28d9);
      border-color: #8b5cf6;
      color: #fff;
    }}

    .btn-auth.btn-provision:hover {{
      background: linear-gradient(135deg, #8b5cf6, #7c3aed);
      box-shadow: 0 0 12px rgba(139, 92, 246, 0.45);
    }}

    .provision-tabs {{
      display: flex;
      gap: 6px;
      margin-bottom: 12px;
    }}

    .provision-tab {{
      flex: 1;
      padding: 7px 10px;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--bg-primary);
      color: var(--text-secondary);
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }}

    .provision-tab.active {{
      background: rgba(139, 92, 246, 0.18);
      border-color: #8b5cf6;
      color: #f8fafc;
    }}

    .provision-textarea {{
      width: 100%;
      min-height: 170px;
      background: #0b0f19;
      color: #e2e8f0;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 8px 10px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 11px;
      line-height: 1.45;
      resize: vertical;
    }}

    .provision-checks {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 6px;
      margin-bottom: 10px;
      font-size: 12px;
    }}

    .provision-checks label {{
      display: flex;
      align-items: center;
      gap: 6px;
      color: var(--text-secondary);
      cursor: pointer;
    }}

    .provision-report {{
      margin-top: 10px;
      background: #0b0f19;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 10px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 11px;
      line-height: 1.45;
      color: #cbd5e1;
      max-height: 180px;
      overflow-y: auto;
      white-space: pre-wrap;
      display: none;
    }}

    .stats-bar {{
      display: flex;
      gap: 8px;
      align-items: center;
      font-size: 11px;
    }}

    .stat-pill {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      padding: 5px 10px;
      border-radius: 6px;
      display: flex;
      align-items: center;
      gap: 5px;
    }}

    .stat-pill strong {{
      color: #fff;
      font-weight: 700;
    }}

    /* Main Workspace Layout */
    .workspace {{
      display: flex;
      flex: 1;
      overflow: hidden;
    }}

    /* Left Sidebar: VLAN Layers Control */
    .sidebar-left {{
      width: 325px;
      background: var(--bg-secondary);
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      flex-shrink: 0;
      z-index: 10;
    }}

    .sidebar-left.collapsed {{
      display: none;
    }}

    .vlan-restore-tab {{
      display: none;
      position: fixed;
      left: 0;
      top: 50%;
      transform: translateY(-50%);
      z-index: 25;
      background: var(--bg-secondary);
      color: var(--text-primary);
      border: 1px solid var(--border);
      border-left: none;
      border-radius: 0 8px 8px 0;
      padding: 12px 7px;
      font-size: 11.5px;
      font-weight: 700;
      letter-spacing: 0.04em;
      writing-mode: vertical-rl;
      text-orientation: mixed;
      cursor: pointer;
      box-shadow: 4px 0 14px rgba(0, 0, 0, 0.45);
      transition: background 0.15s ease, border-color 0.15s ease;
    }}

    .vlan-restore-tab:hover {{
      background: var(--bg-card-hover);
      border-color: var(--accent);
    }}

    .vlan-restore-tab.visible {{
      display: block;
    }}

    .panel-header {{
      padding: 14px 16px;
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}

    .panel-header h2 {{
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-secondary);
      font-weight: 700;
    }}

    .layer-actions {{
      display: flex;
      gap: 6px;
    }}

    .btn-mini {{
      background: var(--bg-card);
      color: var(--text-primary);
      border: 1px solid var(--border);
      padding: 4px 8px;
      border-radius: 5px;
      font-size: 11px;
      cursor: pointer;
    }}

    .btn-mini:hover {{
      background: var(--bg-card-hover);
      border-color: var(--accent);
    }}

    .vlan-list {{
      flex: 1;
      overflow-y: auto;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }}

    .vlan-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-left: 4px solid var(--vlan-color, #3b82f6);
      border-radius: 8px;
      padding: 11px 12px;
      cursor: pointer;
      transition: all 0.15s ease;
      position: relative;
    }}

    .vlan-card:hover {{
      background: var(--bg-card-hover);
    }}

    .vlan-card.active-layer {{
      border-color: var(--vlan-color, #3b82f6);
      box-shadow: 0 0 0 1px var(--vlan-color, #3b82f6), 0 4px 14px rgba(0, 0, 0, 0.35);
    }}

    .vlan-card.inactive-layer {{
      opacity: 0.42;
    }}

    .vlan-card-top {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 4px;
    }}

    .vlan-title {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 700;
      font-size: 13px;
    }}

    .vlan-badge {{
      font-size: 10px;
      font-weight: 800;
      padding: 2px 6px;
      border-radius: 4px;
      color: #fff;
      background: var(--vlan-color, #3b82f6);
    }}

    .vlan-subnet {{
      font-size: 11px;
      color: var(--text-secondary);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      margin-bottom: 8px;
    }}

    .vlan-metrics {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 4px;
      font-size: 10px;
      background: rgba(15, 23, 42, 0.55);
      padding: 6px;
      border-radius: 6px;
    }}

    .metric-box {{
      text-align: center;
    }}

    .metric-box span {{
      display: block;
      font-weight: 700;
      font-size: 12px;
    }}

    .metric-box.blocked span {{
      color: var(--danger);
    }}

    .metric-box.native span {{
      color: var(--success);
    }}

    .metric-box.tagged span {{
      color: #60a5fa;
    }}

    .legend-box {{
      padding: 12px 16px;
      border-top: 1px solid var(--border);
      font-size: 11px;
      color: var(--text-secondary);
      display: flex;
      flex-direction: column;
      gap: 6px;
      background: rgba(15, 23, 42, 0.6);
    }}

    .legend-row {{
      display: flex;
      align-items: center;
      gap: 8px;
    }}

    .legend-line {{
      width: 24px;
      height: 3px;
      border-radius: 2px;
    }}

    .legend-line.solid {{
      background: #10b981;
    }}

    .legend-line.dashed {{
      background: repeating-linear-gradient(90deg, #60a5fa 0, #60a5fa 5px, transparent 5px, transparent 9px);
    }}

    .legend-line.blocked {{
      background: repeating-linear-gradient(90deg, #ef4444 0, #ef4444 4px, transparent 4px, transparent 8px);
    }}

    /* Center Viewport */
    .viewport {{
      flex: 1;
      position: relative;
      background: radial-gradient(circle at center, #131c31 0%, #0b0f19 100%);
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}

    .canvas-toolbar {{
      position: relative;
      flex-shrink: 0;
      z-index: 15;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      background: rgba(17, 24, 39, 0.96);
      padding: 8px 16px;
      border-bottom: 1px solid var(--border);
    }}

    .layer-banner {{
      font-size: 12px;
      font-weight: 600;
      display: flex;
      align-items: center;
      gap: 8px;
    }}

    .toggle-label {{
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      color: var(--text-secondary);
      cursor: pointer;
      margin-left: 8px;
      padding-left: 10px;
      border-left: 1px solid var(--border);
    }}

    .drag-hint-pill {{
      font-size: 11px;
      color: #93c5fd;
      background: rgba(59, 130, 246, 0.15);
      border: 1px solid rgba(59, 130, 246, 0.35);
      padding: 3px 8px;
      border-radius: 5px;
      margin-left: 6px;
    }}

    .canvas-controls {{
      position: absolute;
      bottom: 16px;
      left: 16px;
      z-index: 15;
      display: flex;
      gap: 6px;
    }}

    .ctrl-btn {{
      background: var(--bg-secondary);
      color: var(--text-primary);
      border: 1px solid var(--border);
      padding: 7px 11px;
      border-radius: 6px;
      font-size: 12px;
      cursor: pointer;
      font-weight: 600;
    }}

    .ctrl-btn:hover {{
      border-color: var(--accent);
      background: var(--bg-card);
    }}

    /* SVG Topology Canvas */
    #topology-svg {{
      width: 100%;
      flex: 1;
      min-height: 0;
      cursor: grab;
    }}

    #topology-svg.panning {{
      cursor: grabbing;
    }}

    .draggable-node {{
      cursor: move;
    }}

    .draggable-node.dragging {{
      filter: drop-shadow(0 10px 18px rgba(0, 0, 0, 0.75));
    }}

    .locked-node {{
      cursor: not-allowed;
    }}

    /* 3D Stacked Layer View */
    #stacked-layers-view {{
      display: none;
      width: 100%;
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      padding: 24px 40px 40px 40px;
      perspective: 1200px;
    }}

    .planes-container {{
      max-width: 1100px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 28px;
    }}

    .vlan-plane {{
      background: linear-gradient(135deg, rgba(30, 41, 59, 0.9), rgba(15, 23, 42, 0.94));
      border: 2px solid var(--plane-color, #3b82f6);
      border-radius: 14px;
      padding: 18px 22px;
      box-shadow: 0 16px 35px rgba(0, 0, 0, 0.45), 0 0 20px rgba(59, 130, 246, 0.1);
      position: relative;
      cursor: move;
      transition: box-shadow 0.2s ease;
    }}

    .vlan-plane:hover {{
      box-shadow: 0 20px 40px rgba(0, 0, 0, 0.65);
    }}

    .plane-header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid rgba(148, 163, 184, 0.2);
      padding-bottom: 10px;
      margin-bottom: 14px;
    }}

    .plane-columns {{
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 14px;
    }}

    .plane-col {{
      background: rgba(11, 15, 25, 0.65);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
    }}

    .plane-col h4 {{
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin-bottom: 8px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}

    .chip-list {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }}

    .port-chip {{
      font-size: 11px;
      padding: 4px 8px;
      border-radius: 5px;
      background: var(--bg-card);
      border: 1px solid var(--border);
      display: inline-flex;
      align-items: center;
      gap: 5px;
      cursor: move;
      position: relative;
    }}

    .port-chip.native {{
      border-color: rgba(16, 185, 129, 0.5);
      background: rgba(16, 185, 129, 0.12);
    }}

    .port-chip.tagged {{
      border-color: rgba(59, 130, 246, 0.5);
      background: rgba(59, 130, 246, 0.12);
    }}

    .port-chip.blocked {{
      border-color: rgba(239, 68, 68, 0.55);
      background: rgba(239, 68, 68, 0.15);
      color: #fca5a5;
    }}

    /* Matrix Table View */
    #matrix-view {{
      display: none;
      width: 100%;
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      padding: 20px 28px 40px 28px;
    }}

    /* Pre-Planning Studio View */
    #planning-view, #compute-view {{
      display: none;
      width: 100%;
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      padding: 20px 28px 40px 28px;
      user-select: text;
    }}

    /* Config Export & Spreadsheet Docs View */
    #export-view {{
      display: none;
      width: 100%;
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      padding: 20px 28px 40px 28px;
      user-select: text;
    }}

    /* Network Capacity Calculator View */
    #capacity-view {{
      display: none;
      width: 100%;
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      padding: 20px 28px 40px 28px;
      user-select: text;
    }}

    /* Design Center (Floorplan, Rack Elevation & BOM) */
    #design-view {{
      display: none;
      width: 100%;
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      padding: 20px 28px 40px 28px;
      user-select: text;
    }}

    .floorplan-stage {{
      position: relative;
      width: 100%;
      height: 520px;
      background: #090d16;
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      background-image: linear-gradient(rgba(51,65,85,0.22) 1px, transparent 1px),
                        linear-gradient(90deg, rgba(51,65,85,0.22) 1px, transparent 1px);
      background-size: 40px 40px;
    }}

    .rack-frame {{
      background: #090d16;
      border: 3px solid #475569;
      border-radius: 8px;
      padding: 10px 14px;
      max-width: 540px;
    }}

    .rack-unit {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 8px 12px;
      margin-bottom: 4px;
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 5px;
      font-size: 12px;
      gap: 8px;
    }}

    .cap-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
      gap: 16px;
      margin-bottom: 18px;
    }}

    .cap-card {{
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
      min-width: 0;
      overflow: hidden;
    }}

    .cap-card h3 {{
      font-size: 14px;
      font-weight: 700;
      margin-bottom: 12px;
      color: var(--text-primary);
    }}

    .cap-meter {{
      width: 100%;
      height: 10px;
      background: #0f172a;
      border: 1px solid var(--border);
      border-radius: 999px;
      overflow: hidden;
      margin: 6px 0;
    }}

    .cap-meter-fill {{
      height: 100%;
      border-radius: 999px;
      transition: width 0.2s ease;
    }}

    .export-toolbar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 18px;
      margin-bottom: 18px;
    }}

    .export-actions {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }}

    .sheet-card {{
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: 10px;
      margin-bottom: 18px;
      overflow: hidden;
    }}

    .sheet-card-header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 12px 16px;
      background: rgba(30, 41, 59, 0.7);
      border-bottom: 1px solid var(--border);
      gap: 10px;
      flex-wrap: wrap;
    }}

    .sheet-card-header h3 {{
      font-size: 14px;
      font-weight: 600;
      color: var(--text-primary);
    }}

    .sheet-table-wrap {{
      overflow-x: auto;
      max-height: 360px;
      overflow-y: auto;
    }}

    .sheet-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
    }}

    .sheet-table th {{
      position: sticky;
      top: 0;
      background: #1e293b;
      color: #cbd5e1;
      text-align: left;
      padding: 8px 12px;
      border-bottom: 1px solid var(--border);
      border-right: 1px solid rgba(51, 65, 85, 0.5);
      font-weight: 600;
      white-space: nowrap;
      z-index: 2;
    }}

    .sheet-table td {{
      padding: 7px 12px;
      border-bottom: 1px solid rgba(51, 65, 85, 0.45);
      border-right: 1px solid rgba(51, 65, 85, 0.35);
      color: #e2e8f0;
      white-space: normal;
      overflow-wrap: anywhere;
      word-break: break-word;
      max-width: 260px;
    }}

    .sheet-table tr:hover td {{
      background: rgba(59, 130, 246, 0.08);
    }}

    .planner-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(460px, 1fr));
      gap: 20px;
      margin-bottom: 24px;
    }}

    .planner-card {{
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}

    .planner-card-header {{
      padding: 13px 16px;
      background: var(--bg-card);
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}

    .planner-card-header h3 {{
      font-size: 13px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-primary);
    }}

    .planner-card-body {{
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}

    .planner-form-row {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
      gap: 10px;
      align-items: end;
    }}

    .planner-input-group {{
      display: flex;
      flex-direction: column;
      gap: 4px;
    }}

    .planner-input-group label {{
      font-size: 11px;
      font-weight: 600;
      color: var(--text-secondary);
    }}

    .planner-input-group input,
    .planner-input-group select {{
      background: var(--bg-primary);
      border: 1px solid var(--border);
      color: var(--text-primary);
      padding: 7px 10px;
      border-radius: 6px;
      font-size: 12px;
      outline: none;
    }}

    .planner-input-group input:focus,
    .planner-input-group select:focus {{
      border-color: var(--accent);
    }}

    .port-vlan-tagger {{
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
    }}

    .vlan-cycle-btn {{
      font-size: 10px;
      font-weight: 700;
      padding: 3px 7px;
      border-radius: 4px;
      cursor: pointer;
      border: 1px solid var(--border);
      user-select: none;
      transition: all 0.1s ease;
    }}

    .vlan-cycle-btn.state-native {{
      background: rgba(16, 185, 129, 0.25);
      border-color: #10b981;
      color: #34d399;
    }}

    .vlan-cycle-btn.state-tagged {{
      background: rgba(59, 130, 246, 0.25);
      border-color: #3b82f6;
      color: #60a5fa;
    }}

    .vlan-cycle-btn.state-blocked {{
      background: rgba(239, 68, 68, 0.2);
      border-color: rgba(239, 68, 68, 0.5);
      color: #f87171;
      text-decoration: line-through;
    }}

    .planned-badge {{
      display: inline-block;
      background: rgba(245, 158, 11, 0.2);
      color: #fbbf24;
      border: 1px solid rgba(245, 158, 11, 0.45);
      font-size: 9px;
      font-weight: 800;
      padding: 1px 5px;
      border-radius: 4px;
      margin-left: 5px;
      text-transform: uppercase;
    }}

    /* Visual Topology-Based Planner Canvas */
    .topo-planner-card {{
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: 12px;
      margin-bottom: 24px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}

    .topo-planner-toolbar {{
      padding: 12px 16px;
      background: var(--bg-card);
      border-bottom: 1px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      justify-content: space-between;
    }}

    .palette-group {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }}

    .palette-btn {{
      background: rgba(15, 23, 42, 0.85);
      color: var(--text-primary);
      border: 1px solid var(--border);
      padding: 6px 11px;
      border-radius: 6px;
      font-size: 11.5px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: all 0.15s ease;
    }}

    .palette-btn:hover {{
      border-color: var(--accent);
      background: var(--bg-card-hover);
      transform: translateY(-1px);
    }}

    .palette-btn.active-mode {{
      background: rgba(245, 158, 11, 0.22);
      border-color: #f59e0b;
      color: #fde68a;
      box-shadow: 0 0 12px rgba(245, 158, 11, 0.35);
    }}

    .topo-planner-workspace {{
      display: grid;
      grid-template-columns: 1fr 340px;
      min-height: 540px;
      height: auto;
      background: radial-gradient(circle at center, #141e33 0%, #0b0f19 100%);
    }}

    #planner-topology-svg {{
      width: 100%;
      min-height: 540px;
      height: 100%;
      cursor: grab;
      border-right: 1px solid var(--border);
    }}

    #planner-topology-svg.cable-cursor {{
      cursor: crosshair;
    }}

    .planner-side-editor {{
      padding: 12px 14px;
      overflow-y: visible;
      display: flex;
      flex-direction: column;
      gap: 9px;
      background: rgba(17, 24, 39, 0.75);
    }}

    .matrix-device-card {{
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: 10px;
      margin-bottom: 24px;
      overflow: hidden;
    }}

    .matrix-device-header {{
      padding: 14px 18px;
      background: var(--bg-card);
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}

    table.port-matrix {{
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
    }}

    table.port-matrix th,
    table.port-matrix td {{
      padding: 9px 12px;
      border-bottom: 1px solid rgba(51, 65, 85, 0.6);
      text-align: left;
    }}

    table.port-matrix th {{
      background: rgba(15, 23, 42, 0.7);
      color: var(--text-secondary);
      font-weight: 700;
      font-size: 11px;
      text-transform: uppercase;
    }}

    .cell-badge {{
      display: inline-block;
      padding: 2px 7px;
      border-radius: 4px;
      font-size: 10px;
      font-weight: 700;
      text-transform: uppercase;
    }}

    .cell-native {{
      background: rgba(16, 185, 129, 0.2);
      color: #34d399;
      border: 1px solid rgba(16, 185, 129, 0.4);
    }}

    .cell-tagged {{
      background: rgba(59, 130, 246, 0.2);
      color: #60a5fa;
      border: 1px solid rgba(59, 130, 246, 0.4);
    }}

    .cell-blocked {{
      background: rgba(239, 68, 68, 0.2);
      color: #f87171;
      border: 1px solid rgba(239, 68, 68, 0.45);
    }}

    .cell-disabled {{
      background: rgba(100, 116, 139, 0.2);
      color: #94a3b8;
    }}

    /* Right Inspector Drawer */
    .sidebar-right {{
      width: 390px;
      background: var(--bg-secondary);
      border-left: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      flex-shrink: 0;
      z-index: 10;
    }}

    .sidebar-right.collapsed {{
      display: none;
    }}

    .inspector-restore-tab {{
      display: none;
      position: fixed;
      right: 0;
      top: 50%;
      transform: translateY(-50%);
      z-index: 25;
      background: var(--bg-secondary);
      color: var(--text-primary);
      border: 1px solid var(--border);
      border-right: none;
      border-radius: 8px 0 0 8px;
      padding: 12px 7px;
      font-size: 11.5px;
      font-weight: 700;
      letter-spacing: 0.04em;
      writing-mode: vertical-rl;
      text-orientation: mixed;
      cursor: pointer;
      box-shadow: -4px 0 14px rgba(0, 0, 0, 0.45);
      transition: background 0.15s ease, border-color 0.15s ease;
    }}

    .inspector-restore-tab:hover {{
      background: var(--bg-card-hover);
      border-color: var(--accent);
    }}

    .inspector-restore-tab.visible {{
      display: block;
    }}

    .inspector-content {{
      flex: 1;
      overflow-y: auto;
      padding: 16px;
      user-select: text;
    }}

    .inspector-section {{
      margin-bottom: 18px;
    }}

    .inspector-section h3 {{
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-secondary);
      margin-bottom: 8px;
    }}

    /* Switch Port Grid Visual */
    .switch-faceplate {{
      background: #090d16;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px;
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(42px, 1fr));
      gap: 6px;
      margin-bottom: 14px;
    }}

    .port-jack {{
      height: 40px;
      border-radius: 5px;
      background: var(--bg-card);
      border: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      position: relative;
      font-size: 11px;
      font-weight: 700;
      transition: all 0.12s ease;
    }}

    .port-jack:hover,
    .port-jack.selected {{
      transform: translateY(-2px);
      box-shadow: 0 0 0 2px #fff;
    }}

    .port-jack.port-up {{
      border-bottom: 3px solid var(--success);
    }}

    .port-jack.port-disabled {{
      opacity: 0.35;
      background: #111827;
    }}

    .port-jack.layer-native {{
      background: rgba(16, 185, 129, 0.25);
      border-color: #10b981;
    }}

    .port-jack.layer-tagged {{
      background: rgba(59, 130, 246, 0.25);
      border-color: #3b82f6;
    }}

    .port-jack.layer-blocked {{
      background: rgba(239, 68, 68, 0.28);
      border-color: #ef4444;
      color: #fca5a5;
    }}

    .port-detail-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      margin-bottom: 10px;
    }}

    .port-detail-header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 6px;
    }}

    .vlan-tag-group {{
      margin-top: 8px;
      display: flex;
      flex-direction: column;
      gap: 6px;
      font-size: 11px;
    }}

    .vlan-pill {{
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 2px 7px;
      border-radius: 4px;
      font-size: 10px;
      font-weight: 700;
      margin-right: 4px;
      margin-bottom: 4px;
    }}

    .vlan-pill.blocked {{
      background: rgba(239, 68, 68, 0.2);
      color: #fca5a5;
      border: 1px solid rgba(239, 68, 68, 0.45);
      text-decoration: line-through;
    }}

    .block-reason-box {{
      margin-top: 6px;
      padding: 7px 9px;
      border-radius: 6px;
      background: rgba(239, 68, 68, 0.12);
      border-left: 3px solid var(--danger);
      font-size: 11px;
      color: #fecaca;
    }}

    /* Auth Modals (Login & API Key) */
    .modal-backdrop {{
      display: none;
      position: fixed;
      inset: 0;
      background: rgba(5, 8, 15, 0.78);
      backdrop-filter: blur(6px);
      z-index: 100;
      align-items: center;
      justify-content: center;
      padding: 20px;
    }}

    .modal-backdrop.open {{
      display: flex;
    }}

    .modal-card {{
      width: 100%;
      max-width: 460px;
      background: var(--bg-secondary);
      border: 1px solid var(--border);
      border-radius: 12px;
      box-shadow: 0 24px 48px rgba(0, 0, 0, 0.65);
      overflow: hidden;
      user-select: text;
    }}

    .modal-header {{
      padding: 16px 20px;
      background: var(--bg-card);
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}

    .modal-header h3 {{
      font-size: 15px;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 8px;
    }}

    .modal-close {{
      background: transparent;
      border: none;
      color: var(--text-secondary);
      font-size: 20px;
      cursor: pointer;
      line-height: 1;
    }}

    .modal-close:hover {{
      color: #fff;
    }}

    .modal-body {{
      padding: 18px 20px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }}

    .form-group {{
      display: flex;
      flex-direction: column;
      gap: 5px;
    }}

    .form-group label {{
      font-size: 12px;
      font-weight: 600;
      color: var(--text-secondary);
    }}

    .form-group input {{
      background: var(--bg-primary);
      border: 1px solid var(--border);
      color: var(--text-primary);
      padding: 9px 12px;
      border-radius: 7px;
      font-size: 13px;
      outline: none;
    }}

    .form-group input:focus {{
      border-color: var(--accent);
      box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.25);
    }}

    .cli-preview-box {{
      background: #070a12;
      border: 1px solid var(--border);
      border-radius: 7px;
      padding: 10px 12px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11px;
      color: #93c5fd;
      word-break: break-all;
      line-height: 1.45;
    }}

    .status-msg {{
      font-size: 12px;
      padding: 8px 10px;
      border-radius: 6px;
      display: none;
    }}

    .status-msg.info {{
      display: block;
      background: rgba(59, 130, 246, 0.15);
      border: 1px solid rgba(59, 130, 246, 0.4);
      color: #bfdbfe;
    }}

    .status-msg.success {{
      display: block;
      background: rgba(16, 185, 129, 0.15);
      border: 1px solid rgba(16, 185, 129, 0.4);
      color: #a7f3d0;
    }}

    .status-msg.error {{
      display: block;
      background: rgba(239, 68, 68, 0.15);
      border: 1px solid rgba(239, 68, 68, 0.45);
      color: #fecaca;
    }}

    .modal-footer {{
      padding: 14px 20px;
      border-top: 1px solid var(--border);
      background: rgba(15, 23, 42, 0.5);
      display: flex;
      justify-content: flex-end;
      gap: 10px;
    }}
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <div class="brand-logo">U</div>
      <div class="brand-title">
        <h1>UniFi Network &amp; VLAN Layer Visualizer</h1>
        <p id="header-subtitle">Site: {safe_site} &bull; Host: {safe_host}</p>
      </div>
    </div>

    <div class="view-tabs">
      <button class="view-tab active" onclick="switchView('topology')" id="tab-topology">
        Interactive Topology Map
      </button>
      <button class="view-tab" onclick="switchView('stacked')" id="tab-stacked">
        Stacked VLAN Layers (3D Planes)
      </button>
      <button class="view-tab" onclick="switchView('matrix')" id="tab-matrix">
        Port &amp; Blocked VLAN Matrix
      </button>
      <button class="view-tab" onclick="switchView('planning')" id="tab-planning">
        &#x1F4D0; Pre-Planning Studio (IPAM &amp; VLANs)
      </button>
      <button class="view-tab" onclick="switchView('compute')" id="tab-compute">
        &#x2638; K8s, Hypervisors &amp; Endpoints
      </button>
      <button class="view-tab" onclick="switchView('export')" id="tab-export">
        &#x1F4CA; Config Export &amp; Docs
      </button>
      <button class="view-tab" onclick="switchView('capacity')" id="tab-capacity">
        &#x1F9EE; Capacity Calculator
      </button>
      <button class="view-tab" onclick="switchView('design')" id="tab-design">
        &#x1F3A8; Design Center
      </button>
    </div>

    <div class="header-right">
      <div class="auth-buttons">
        <button class="btn-auth btn-login" onclick="openAuthModal('login')" id="btn-open-login">
          &#x1F510; Login
        </button>
        <button class="btn-auth btn-apikey" onclick="openAuthModal('apikey')" id="btn-open-apikey">
          &#x1F511; API Key
        </button>
        <button class="btn-auth btn-provision" onclick="openProvisionModal()" id="btn-open-provision" title="Clone stack or preconfigure VLANs &amp; port profiles">
          &#x1F680; Provision / Clone
        </button>
      </div>

      <div class="stats-bar">
        <div class="stat-pill">ISPs: <strong id="stat-isps">4 / 8 Max</strong></div>
        <div class="stat-pill">VLANs: <strong id="stat-vlans">0</strong></div>
        <div class="stat-pill">Devices: <strong id="stat-devices">0</strong></div>
        <div class="stat-pill">Clients: <strong id="stat-clients">0</strong></div>
      </div>
    </div>
  </header>

  <div class="workspace">
    <!-- Left Sidebar: VLAN Layer Selector -->
    <aside class="sidebar-left" id="sidebar-left">
      <div class="panel-header">
        <h2>VLAN Layers</h2>
        <div class="layer-actions" style="display:flex; gap:6px;">
          <button class="btn-mini" onclick="selectAllLayers()" title="Show all VLAN layers together">All VLANs</button>
          <button class="btn-mini" onclick="toggleLeftVlanPanel()" title="Hide VLAN Layers off to the side">&#x25C2; Hide</button>
        </div>
      </div>

      <div style="display:flex; gap:6px; padding:8px 14px; border-bottom:1px solid var(--border); background:rgba(15,23,42,0.45);">
        <button class="btn-mini" style="flex:1;" onclick="exportVlansJson()" title="Export all VLANs as a reusable JSON file">&#x2B07; Export VLANs</button>
        <button class="btn-mini" style="flex:1;" onclick="triggerImportVlans()" title="Import VLANs from a JSON file">&#x2B06; Import VLANs</button>
        <input type="file" id="import-vlans-file" accept=".json,application/json" style="display:none;" onchange="handleImportVlansFile(event)" />
      </div>

      <div class="vlan-list" id="vlan-layer-list"></div>

      <div class="legend-box">
        <div style="font-weight:700; color:var(--text-primary); margin-bottom:2px;">Layer Link &amp; Port Legend</div>
        <div class="legend-row">
          <span class="legend-line solid"></span>
          <span>Native (Untagged PVID) on link/port</span>
        </div>
        <div class="legend-row">
          <span class="legend-line dashed"></span>
          <span>Tagged (802.1Q Trunked) on link/port</span>
        </div>
        <div class="legend-row">
          <span class="legend-line blocked"></span>
          <span><strong>Blocked VLAN</strong> (Pruned / Restricted on port)</span>
        </div>
        <div class="legend-row">
          <span style="width:24px; height:3px; border-radius:2px; background:repeating-linear-gradient(90deg, #f59e0b 0 6px, transparent 6px 9px, #ef4444 9px 11px, transparent 11px 14px);"></span>
          <span><strong>&#x1F512; Dedicated Isolated VLAN Line</strong> (Parallel Conduit)</span>
        </div>
        <div class="legend-row">
          <span style="width:24px; text-align:center; color:#fb7185; font-weight:900; font-size:11px;">&#x22A3; &#x2702;</span>
          <span><strong>VLAN Truncation</strong> (Pruned / Terminated at Trunk Boundary)</span>
        </div>
        <div class="legend-row">
          <span style="width:24px; text-align:center; color:#34d399; font-weight:900; font-size:10px;">&#x1F310; / &#x1F6AB;</span>
          <span><strong>WAN Failover Policy</strong> (Internet Allowed vs Cut Off in Failover)</span>
        </div>
        <div style="margin-top:8px; padding-top:8px; border-top:1px solid var(--border); font-size:10px; font-weight:800; color:#93c5fd; text-transform:uppercase; letter-spacing:0.05em;">
          Link Type Color Coding
        </div>
        <div class="legend-row">
          <span class="legend-line" style="background:#10b981; height:3.5px;"></span>
          <span><strong>WAN Primary</strong> (Active ISP Uplink)</span>
        </div>
        <div class="legend-row">
          <span class="legend-line" style="background:repeating-linear-gradient(90deg, #f59e0b 0 6px, transparent 6px 10px);"></span>
          <span><strong>WAN Failover</strong> (Standby / Backup ISP)</span>
        </div>
        <div class="legend-row">
          <span class="legend-line" style="background:#06b6d4; height:3.5px;"></span>
          <span><strong>Fiber / SFP+ / DAC</strong> (10G–100G Optical/Twinax)</span>
        </div>
        <div class="legend-row">
          <span class="legend-line" style="background:#3b82f6; height:3px;"></span>
          <span><strong>Copper Ethernet</strong> (Cat5e / Cat6 / Cat6A / PoE+)</span>
        </div>
        <div class="legend-row">
          <span class="legend-line" style="background:repeating-linear-gradient(90deg, #ec4899 0 3px, transparent 3px 6px);"></span>
          <span><strong>Wireless WiFi</strong> (WiFi 6E / 6 / 5GHz / 2.4GHz)</span>
        </div>
        <div class="legend-row">
          <span class="legend-line" style="background:repeating-linear-gradient(90deg, #a855f7 0 5px, transparent 5px 8px);"></span>
          <span><strong>Virtual vSwitch</strong> (VirtIO / Hypervisor Bridge)</span>
        </div>
      </div>
    </aside>

    <!-- Center Viewport -->
    <main class="viewport">
      <div class="canvas-toolbar">
        <div class="layer-banner" id="active-layer-banner">
          Active Layer: <span style="color:#60a5fa">All VLANs Combined</span>
        </div>
        <div style="display:flex; align-items:center; gap:6px; font-size:12px;">
          <span style="color:#93c5fd; font-weight:700;">&#x1F310; WAN / Failover State:</span>
          <select id="select-failover-state"
                  style="background:#0f172a; color:#f8fafc; border:1px solid #3b82f6; border-radius:6px; padding:3px 8px; font-size:11.5px; font-weight:700;"
                  onchange="setSimulatedFailoverState(this.value)">
          </select>
        </div>
        <label class="toggle-label">
          <input type="checkbox" id="toggle-clients" checked onchange="renderAll()" />
          Show Clients
        </label>
        <label class="toggle-label">
          <input type="checkbox" id="toggle-blocked-links" checked onchange="renderAll()" />
          Highlight Blocked Ports/Links
        </label>
        <label class="toggle-label">
          <input type="checkbox" id="toggle-isolated-truncation" checked onchange="renderAll()" />
          &#x1F512; Dedicated Isolated Lines &amp; &#x2702; Truncation
        </label>
        <span class="drag-hint-pill" id="drag-hint-pill">&#x2725; Drag any block to move it</span>
      </div>

      <!-- View 1: Interactive SVG Topology -->
      <svg id="topology-svg" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="3" result="blur" />
            <feComposite in="SourceGraphic" in2="blur" operator="over" />
          </filter>
        </defs>
        <g id="viewport-group">
          <g id="links-layer"></g>
          <g id="link-pills-layer"></g>
          <g id="nodes-layer"></g>
        </g>
      </svg>

      <div class="canvas-controls" id="canvas-zoom-controls">
        <button class="ctrl-btn" onclick="zoomCanvas(1.2)">+ Zoom In</button>
        <button class="ctrl-btn" onclick="zoomCanvas(0.82)">- Zoom Out</button>
        <button class="ctrl-btn" onclick="resetCamera()">Center View</button>
        <button class="ctrl-btn" onclick="resetBlockPositions()">Reset Block Positions</button>
      </div>

      <!-- View 2: Stacked 3D VLAN Planes -->
      <div id="stacked-layers-view">
        <div class="planes-container" id="planes-container"></div>
      </div>

      <!-- View 3: Full Port & Blocked VLAN Matrix -->
      <div id="matrix-view">
        <div id="matrix-container"></div>
      </div>

      <!-- View 4: Pre-Planning Studio (Pre-VLANning, Pre-Addressing & Infrastructure Layout) -->
      <div id="planning-view">
        <div id="planning-container"></div>
      </div>

      <!-- View 4.5: Full-Page K8s, Hypervisors & Endpoints Pre-Configuration -->
      <div id="compute-view">
        <div id="compute-container"></div>
      </div>

      <!-- View 5: Full Config Spreadsheet Export & Documentation -->
      <div id="export-view">
        <div id="export-container"></div>
      </div>

      <!-- View 6: Approximate Network Capacity Calculator -->
      <div id="capacity-view">
        <div id="capacity-container"></div>
      </div>

      <!-- View 7: UniFi Design Center (Floorplan, Rack Elevation & BOM) -->
      <div id="design-view">
        <div id="design-container"></div>
      </div>
    </main>

    <!-- Right Sidebar: Device & Per-Port Blocked VLAN Inspector -->
    <aside class="sidebar-right" id="sidebar-right">
      <div class="panel-header">
        <h2 id="inspector-title">Port &amp; VLAN Inspector</h2>
        <button class="btn-mini" onclick="toggleRightInspector()" title="Hide Port &amp; VLAN Inspector off to the side">Hide &#x25B8;</button>
      </div>
      <div class="inspector-content" id="inspector-body"></div>
    </aside>
    <button class="inspector-restore-tab" id="inspector-restore-tab" onclick="toggleRightInspector()" title="Show Port &amp; VLAN Inspector">
      &#x25C2; Port &amp; VLAN Inspector
    </button>
    <button class="vlan-restore-tab" id="vlan-restore-tab" onclick="toggleLeftVlanPanel()" title="Show VLAN Layers">
      VLAN Layers &#x25B8;
    </button>
  </div>

  <!-- Modal 1: Local Admin Username & Password Login -->
  <div class="modal-backdrop" id="modal-login">
    <div class="modal-card">
      <div class="modal-header">
        <h3>&#x1F510; UniFi OS Console Login</h3>
        <button class="modal-close" onclick="closeAuthModals()">&times;</button>
      </div>
      <div class="modal-body">
        <div class="form-group">
          <label for="login-host">UniFi OS Console URL / IP</label>
          <input type="text" id="login-host" placeholder="https://192.168.1.1" value="https://192.168.1.1" oninput="updateLoginCliPreview()" />
        </div>
        <div class="form-group">
          <label for="login-site">Site Name</label>
          <input type="text" id="login-site" placeholder="default" value="default" oninput="updateLoginCliPreview()" />
        </div>
        <div class="form-group">
          <label for="login-user">Local Admin Username</label>
          <input type="text" id="login-user" placeholder="admin" oninput="updateLoginCliPreview()" />
        </div>
        <div class="form-group">
          <label for="login-pass">Password</label>
          <input type="password" id="login-pass" placeholder="••••••••••••" oninput="updateLoginCliPreview()" />
        </div>
        <div class="form-group">
          <label>Equivalent CLI Command (or click Connect Live below)</label>
          <div class="cli-preview-box" id="login-cli-preview">
            python3 unifi_mapper.py --host https://192.168.1.1 --username admin --password '***' --open
          </div>
        </div>
        <div class="status-msg" id="login-status"></div>
      </div>
      <div class="modal-footer">
        <button class="btn-auth" onclick="copyText('login-cli-preview')">Copy CLI Command</button>
        <button class="btn-auth btn-login" onclick="submitLoginConnect()">Connect &amp; Map Network</button>
      </div>
    </div>
  </div>

  <!-- Modal 2: UniFi OS API Key -->
  <div class="modal-backdrop" id="modal-apikey">
    <div class="modal-card">
      <div class="modal-header">
        <h3>&#x1F511; Connect with UniFi API Key</h3>
        <button class="modal-close" onclick="closeAuthModals()">&times;</button>
      </div>
      <div class="modal-body">
        <div class="form-group">
          <label for="apikey-host">UniFi OS Console URL / IP</label>
          <input type="text" id="apikey-host" placeholder="https://192.168.1.1" value="https://192.168.1.1" oninput="updateApiKeyCliPreview()" />
        </div>
        <div class="form-group">
          <label for="apikey-site">Site Name</label>
          <input type="text" id="apikey-site" placeholder="default" value="default" oninput="updateApiKeyCliPreview()" />
        </div>
        <div class="form-group">
          <label for="apikey-val">UniFi OS API Key (X-API-KEY)</label>
          <input type="password" id="apikey-val" placeholder="Paste API Key from Control Plane -> Integrations" oninput="updateApiKeyCliPreview()" />
        </div>
        <div class="form-group">
          <label>Equivalent CLI Command (or click Connect Live below)</label>
          <div class="cli-preview-box" id="apikey-cli-preview">
            python3 unifi_mapper.py --host https://192.168.1.1 --api-key 'YOUR_API_KEY' --open
          </div>
        </div>
        <div class="status-msg" id="apikey-status"></div>
      </div>
      <div class="modal-footer">
        <button class="btn-auth" onclick="copyText('apikey-cli-preview')">Copy CLI Command</button>
        <button class="btn-auth btn-apikey" onclick="submitApiKeyConnect()">Connect with API Key</button>
      </div>
    </div>
  </div>

  <!-- Provision / Clone Stack & Preconfigure VLANs/Port Profiles Modal -->
  <div class="modal-backdrop" id="modal-provision">
    <div class="modal-card" style="width: 680px; max-width: 95vw; max-height: 92vh; display: flex; flex-direction: column;">
      <div class="modal-header">
        <h3>&#x1F680; Provision / Clone Stack &amp; Preconfigure VLANs</h3>
        <button class="modal-close" onclick="closeAuthModals()">&times;</button>
      </div>
      <div class="modal-body" style="overflow-y: auto;">
        <div class="provision-tabs">
          <button class="provision-tab active" id="prov-tab-template" onclick="switchProvisionTab('template')">
            Preconfigure VLANs &amp; Port Profiles
          </button>
          <button class="provision-tab" id="prov-tab-clone" onclick="switchProvisionTab('clone')">
            Clone Current Stack to Target
          </button>
        </div>

        <!-- Tab 1: Preconfigure VLANs & Port Profiles -->
        <div id="prov-pane-template">
          <div style="display: flex; gap: 6px; margin-bottom: 8px; flex-wrap: wrap;">
            <button class="btn-mini" onclick="loadCurrentTemplate()">&#x1F4E5; Read Existing VLANs &amp; Profiles</button>
            <button class="btn-mini" onclick="loadStarterTemplate()">&#x2728; Load Starter Template</button>
            <button class="btn-mini" onclick="downloadTemplateJson()">&#x1F4BE; Download JSON</button>
          </div>
          <div class="form-group">
            <label for="prov-template-json">VLANs &amp; Port Profiles Template JSON (uses VLAN IDs/names, auto-remaps _ids)</label>
            <textarea id="prov-template-json" class="provision-textarea" placeholder="Click 'Read Existing VLANs &amp; Profiles' or 'Load Starter Template'..."></textarea>
          </div>
        </div>

        <!-- Tab 2: Clone Full Stack -->
        <div id="prov-pane-clone" style="display: none;">
          <div class="form-group">
            <label>Sections to Sync from Current Stack</label>
            <div class="provision-checks">
              <label><input type="checkbox" class="prov-sec" value="networks" checked /> VLANs / Networks</label>
              <label><input type="checkbox" class="prov-sec" value="port_profiles" checked /> Port Profiles</label>
              <label><input type="checkbox" class="prov-sec" value="wlans" checked /> WiFi SSIDs</label>
              <label><input type="checkbox" class="prov-sec" value="firewall_rules" checked /> Firewall Rules</label>
              <label><input type="checkbox" class="prov-sec" value="traffic_rules" checked /> Traffic Rules</label>
              <label><input type="checkbox" class="prov-sec" value="port_overrides" checked /> Device Port Overrides</label>
            </div>
          </div>
          <div class="form-group">
            <label for="prov-device-map">Optional Device Mapping JSON (<code>{{"Source-Name-or-MAC": "Target-Name-or-MAC"}}</code>)</label>
            <textarea id="prov-device-map" class="provision-textarea" style="min-height: 70px;" placeholder='{{ "UDM-Pro-Core": "Branch-UDM" }}'></textarea>
          </div>
        </div>

        <!-- Target Controller Credentials -->
        <div style="border-top: 1px solid var(--border); padding-top: 10px; margin-top: 6px;">
          <div style="display: grid; grid-template-columns: 2fr 1fr; gap: 10px;">
            <div class="form-group">
              <label for="prov-target-host">Target UniFi OS Console URL (leave blank for offline Dry-Run)</label>
              <input type="text" id="prov-target-host" placeholder="https://192.168.50.1" />
            </div>
            <div class="form-group">
              <label for="prov-target-site">Target Site</label>
              <input type="text" id="prov-target-site" value="default" placeholder="default" />
            </div>
          </div>
          <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px;">
            <div class="form-group">
              <label for="prov-auth-type">Auth Method</label>
              <select id="prov-auth-type" onchange="toggleProvisionAuthFields()" style="width: 100%; padding: 8px; background: var(--bg-primary); color: var(--text-primary); border: 1px solid var(--border); border-radius: 6px;">
                <option value="login">Local Admin Login</option>
                <option value="apikey">API Key</option>
              </select>
            </div>
            <div class="form-group" id="prov-user-wrap">
              <label for="prov-target-user">Target Username</label>
              <input type="text" id="prov-target-user" placeholder="admin" />
            </div>
            <div class="form-group" id="prov-pass-wrap">
              <label for="prov-target-pass">Target Password</label>
              <input type="password" id="prov-target-pass" placeholder="••••••••" />
            </div>
            <div class="form-group" id="prov-apikey-wrap" style="display: none; grid-column: span 2;">
              <label for="prov-target-apikey">Target API Key (X-API-KEY)</label>
              <input type="password" id="prov-target-apikey" placeholder="Paste Target API Key" />
            </div>
          </div>
        </div>

        <div class="status-msg" id="prov-status"></div>
        <pre class="provision-report" id="prov-report"></pre>
      </div>
      <div class="modal-footer">
        <button class="btn-auth" onclick="checkStackCompatibility()">&#x1F6E1; Check Compatibility</button>
        <button class="btn-auth" onclick="submitProvision(true)">&#x1F50D; Dry-Run Preview</button>
        <button class="btn-auth btn-provision" onclick="submitProvision(false)">&#x26A1; Apply Live to Target</button>
      </div>
    </div>
  </div>

  <!-- Modal 4: Configure ISP Details -->
  <div class="modal-backdrop" id="modal-edit-isp">
    <div class="modal-card" style="width: 580px; max-width: 95vw;">
      <div class="modal-header">
        <h3>&#x1F310; Configure ISP &amp; WAN Details</h3>
        <button class="modal-close" onclick="closeAuthModals()">&times;</button>
      </div>
      <div class="modal-body">
        <input type="hidden" id="edit-isp-id" />
        <div style="display: grid; grid-template-columns: 2fr 1fr; gap: 10px;">
          <div class="form-group">
            <label for="edit-isp-name">ISP Name / Label</label>
            <input type="text" id="edit-isp-name" placeholder="Primary Fiber ISP" />
          </div>
          <div class="form-group">
            <label for="edit-isp-wanslot">WAN Slot</label>
            <input type="text" id="edit-isp-wanslot" placeholder="WAN1" />
          </div>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px;">
          <div class="form-group">
            <label for="edit-isp-provider">Provider / Carrier</label>
            <input type="text" id="edit-isp-provider" placeholder="AT&amp;T Fiber" />
          </div>
          <div class="form-group">
            <label for="edit-isp-port">Gateway Port #</label>
            <input type="number" id="edit-isp-port" min="1" max="64" />
          </div>
          <div class="form-group">
            <label for="edit-isp-ip">Public IP / DHCP</label>
            <input type="text" id="edit-isp-ip" placeholder="DHCP or Static IP" />
          </div>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px;">
          <div class="form-group">
            <label for="edit-isp-down">Download (Mbps)</label>
            <input type="number" id="edit-isp-down" min="1" />
          </div>
          <div class="form-group">
            <label for="edit-isp-up">Upload (Mbps)</label>
            <input type="number" id="edit-isp-up" min="1" />
          </div>
          <div class="form-group">
            <label for="edit-isp-latency">Latency (ms)</label>
            <input type="number" id="edit-isp-latency" min="0" />
          </div>
        </div>
        <div style="display: grid; grid-template-columns: 2fr 1fr 1fr; gap: 10px;">
          <div class="form-group">
            <label for="edit-isp-medium">Connection Medium</label>
            <input type="text" id="edit-isp-medium" placeholder="Single-Mode Fiber ONT → 2.5G WAN1" />
          </div>
          <div class="form-group">
            <label for="edit-isp-sla-lat">SLA Latency (ms)</label>
            <input type="number" id="edit-isp-sla-lat" min="1" />
          </div>
          <div class="form-group">
            <label for="edit-isp-sla-loss">SLA Loss (%)</label>
            <input type="number" id="edit-isp-sla-loss" min="0" max="100" step="0.5" />
          </div>
        </div>
        <div class="form-group">
          <label for="edit-isp-policy">Failover / Routing Policy Description</label>
          <input type="text" id="edit-isp-policy" placeholder="Primary Active (All VLANs &amp; Devices)" />
        </div>
        <label style="display:flex; align-items:center; gap:8px; font-size:12px; color:var(--text-secondary); cursor:pointer;">
          <input type="checkbox" id="edit-isp-metered" />
          Metered / Data-Capped Connection (e.g. LTE/5G or Satellite)
        </label>
      </div>
      <div class="modal-footer">
        <button class="btn-auth" onclick="closeAuthModals()">Cancel</button>
        <button class="btn-auth btn-login" onclick="saveIspEditModal()">Save ISP Configuration</button>
      </div>
    </div>
  </div>

  <script>
    function escapeHtml(val) {{
      return String(val == null ? '' : val)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }}

    async function apiFetch(url, options = {{}}) {{
      const headers = Object.assign({{}}, options.headers || {{}});
      let token = '';
      try {{ token = sessionStorage.getItem('unifi_server_token') || ''; }} catch (e) {{}}
      if (token) headers['X-Server-Token'] = token;

      let res = await fetch(url, Object.assign({{}}, options, {{ headers }}));
      if (res.status === 401) {{
        const entered = prompt('Server authentication required. Enter UNIFI_SERVER_TOKEN:');
        if (entered && entered.trim()) {{
          token = entered.trim();
          try {{ sessionStorage.setItem('unifi_server_token', token); }} catch (e) {{}}
          headers['X-Server-Token'] = token;
          res = await fetch(url, Object.assign({{}}, options, {{ headers }}));
        }}
      }}
      return res;
    }}

    let TOPOLOGY = {json_payload};

    // State
    let selectedVlanId = null; // null = All VLANs, number = specific VLAN layer isolated
    let selectedNodeId = null;
    let selectedPortIdx = null;
    let currentView = 'topology';

    // Pan & Zoom state
    let transform = {{ x: 60, y: 40, k: 0.95 }};
    let isPanning = false;
    let panStart = {{ x: 0, y: 0 }};

    // Per-Layer & Global Draggable Node Positions
    // Keyed by layerKey ('all' or 'vlan_<id>') -> {{ nodeId: {{ x, y }} }}
    let layerNodePositions = {{}};
    let activeDragNode = null; // {{ id, startMouseX, startMouseY, origX, origY, hasMoved }}

    // Draggable 3D Planes / Chips state
    let activeHtmlDrag = null;

    function getLayerKey() {{
      return selectedVlanId === null ? 'all' : `vlan_${{selectedVlanId}}`;
    }}

    function getCurrentPositionsMap() {{
      const key = getLayerKey();
      if (!layerNodePositions[key]) {{
        // Clone from 'all' default layout so each VLAN layer topology can be arranged independently!
        layerNodePositions[key] = JSON.parse(JSON.stringify(layerNodePositions['all'] || {{}}));
      }}
      return layerNodePositions[key];
    }}

    function init() {{
      updateTopCounters();
      computeDefaultHierarchicalLayout();
      loadSavedPositions();
      setupCanvasInteractions();

      if (TOPOLOGY.devices.length > 0) {{
        selectedNodeId = TOPOLOGY.devices[0].mac;
      }}

      renderAll();
    }}

    function ensureWanConfig() {{
      if (!TOPOLOGY.wan_config) {{
        TOPOLOGY.wan_config = {{
          max_supported_isps: 8,
          active_failover_state: 'normal',
          failover_policy_summary: 'Multi-WAN Tiered Failover Policy (Max Supported ISPs: 8)',
          isps: []
        }};
      }}
      if (!TOPOLOGY.wan_config.max_supported_isps) TOPOLOGY.wan_config.max_supported_isps = 8;
      if (!TOPOLOGY.wan_config.active_failover_state) TOPOLOGY.wan_config.active_failover_state = 'normal';
      if (!Array.isArray(TOPOLOGY.wan_config.isps)) TOPOLOGY.wan_config.isps = [];
      return TOPOLOGY.wan_config;
    }}

    function getActiveWanIsp() {{
      const wan = ensureWanConfig();
      const state = wan.active_failover_state || 'normal';
      if (state === 'normal') {{
        return wan.isps.find(i => i.role === 'primary') || wan.isps[0] || null;
      }}
      return wan.isps.find(i => i.id === state) || wan.isps[0] || null;
    }}

    function isFailoverModeActive() {{
      const wan = ensureWanConfig();
      const activeIsp = getActiveWanIsp();
      if (!activeIsp) return false;
      return wan.active_failover_state !== 'normal' && activeIsp.role !== 'primary';
    }}

    function setSimulatedFailoverState(stateVal) {{
      const wan = ensureWanConfig();
      wan.active_failover_state = stateVal || 'normal';
      renderAll();
    }}

    function doesEntityGetInternetInFailover(entity, isDevice, ispObj) {{
      const isp = ispObj || getActiveWanIsp();
      if (!isp) return true;
      if (entity.failover_override === 'always_allow') return true;
      if (entity.failover_override === 'always_block') return false;

      const tier = entity.failover_tier || (isDevice ? 'critical' : 'standard');
      const allowedTiers = isp.allowed_device_tiers || ['critical', 'standard', 'restricted'];
      if (!allowedTiers.includes(tier)) return false;

      if (!isDevice && entity.vlan_id !== undefined && entity.vlan_id !== null) {{
        const allowedVlans = isp.allowed_vlans || [];
        if (allowedVlans.length > 0 && !allowedVlans.includes(entity.vlan_id)) {{
          return false;
        }}
      }}
      return true;
    }}

    function updateTopCounters() {{
      const wan = ensureWanConfig();
      document.getElementById('stat-vlans').textContent = TOPOLOGY.vlans.length;
      document.getElementById('stat-devices').textContent = TOPOLOGY.devices.length;
      document.getElementById('stat-clients').textContent = TOPOLOGY.clients.length;
      const ispStatEl = document.getElementById('stat-isps');
      if (ispStatEl) {{
        ispStatEl.textContent = `${{wan.isps.length}} / ${{wan.max_supported_isps}} Max`;
      }}
      const failSel = document.getElementById('select-failover-state');
      if (failSel) {{
        const curState = wan.active_failover_state || 'normal';
        const primaryIsp = wan.isps.find(i => i.role === 'primary') || wan.isps[0];
        let optsHtml = `<option value="normal" ${{curState === 'normal' ? 'selected' : ''}}>🟢 Normal (${{primaryIsp ? primaryIsp.wan_id + ': ' + primaryIsp.name : 'Primary WAN'}})</option>`;
        wan.isps.forEach(isp => {{
          if (isp.role === 'primary') return;
          const label = `🚨 Failover → ${{isp.wan_id}}: ${{isp.name}} (${{isp.metered ? 'Metered/Critical Only' : 'Broadband Backup'}})`;
          optsHtml += `<option value="${{isp.id}}" ${{curState === isp.id ? 'selected' : ''}}>${{label}}</option>`;
        }});
        failSel.innerHTML = optsHtml;
      }}
      document.getElementById('header-subtitle').innerHTML =
        `Site: ${{TOPOLOGY.metadata.site}} &bull; Host: ${{TOPOLOGY.metadata.host}} &bull; Multi-WAN: ${{wan.isps.length}}/${{wan.max_supported_isps}} ISPs`;
    }}

    function getNodeBoxDimensions(nodeId) {{
      if (String(nodeId).startsWith('isp_')) {{
        return {{ w: 230, h: 96 }};
      }}
      const isClient = String(nodeId).startsWith('client_');
      if (isClient) {{
        const clObj = TOPOLOGY.clients.find(c => c.id === nodeId);
        if (clObj && clObj.node_type && clObj.node_type !== 'endpoint') {{
          return {{ w: 210, h: 88 }};
        }}
        return {{ w: 186, h: 78 }};
      }}
      // Include generous visual padding around every block so labels, borders, and port badges never touch or overlap
      return {{ w: 280, h: 132 }};
    }}

    function resolveCollisionsInMap(posMap, pinnedId = null) {{
      const ids = Object.keys(posMap);
      if (ids.length <= 1) return;

      const iterations = 60;
      for (let iter = 0; iter < iterations; iter++) {{
        let movedAny = false;
        for (let i = 0; i < ids.length; i++) {{
          for (let j = i + 1; j < ids.length; j++) {{
            const idA = ids[i];
            const idB = ids[j];
            const posA = posMap[idA];
            const posB = posMap[idB];
            if (!posA || !posB) continue;

            const dimA = getNodeBoxDimensions(idA);
            const dimB = getNodeBoxDimensions(idB);

            const minDistX = (dimA.w + dimB.w) / 2;
            const minDistY = (dimA.h + dimB.h) / 2;

            let dx = posB.x - posA.x;
            let dy = posB.y - posA.y;

            // Break exact symmetry if two blocks share identical coordinates
            if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) {{
              dx = (i % 2 === 0 ? 1 : -1) * 4;
              dy = (j % 2 === 0 ? 1 : -1) * 2;
            }}

            const overlapX = minDistX - Math.abs(dx);
            const overlapY = minDistY - Math.abs(dy);

            if (overlapX > 0 && overlapY > 0) {{
              movedAny = true;
              // Push apart along the axis requiring minimal displacement (preferring horizontal spread on same tier)
              if (overlapX < overlapY * 1.35) {{
                const signX = dx >= 0 ? 1 : -1;
                if (pinnedId === idA) {{
                  posB.x += signX * overlapX;
                }} else if (pinnedId === idB) {{
                  posA.x -= signX * overlapX;
                }} else {{
                  posA.x -= signX * (overlapX / 2);
                  posB.x += signX * (overlapX / 2);
                }}
              }} else {{
                const signY = dy >= 0 ? 1 : -1;
                if (pinnedId === idA) {{
                  posB.y += signY * overlapY;
                }} else if (pinnedId === idB) {{
                  posA.y -= signY * overlapY;
                }} else {{
                  posA.y -= signY * (overlapY / 2);
                  posB.y += signY * (overlapY / 2);
                }}
              }}
            }}
          }}
        }}
        if (!movedAny) break;
      }}
    }}

    function findNonOverlappingSpot(posMap, nodeId, prefX, prefY) {{
      const candidate = {{ x: prefX, y: prefY }};
      posMap[nodeId] = candidate;
      resolveCollisionsInMap(posMap, null);
      return posMap[nodeId];
    }}

    function computeDefaultHierarchicalLayout() {{
      const basePositions = {{}};
      const gateways = TOPOLOGY.devices.filter(d => d.role === 'gateway');
      const switches = TOPOLOGY.devices.filter(d => d.role === 'switch');
      const aps = TOPOLOGY.devices.filter(d => d.role === 'ap');

      const gwMacs = new Set(gateways.map(g => g.mac));
      const coreSwitches = switches.filter(s => s.uplink && gwMacs.has((s.uplink.uplink_mac || '').toLowerCase()));
      const coreMacs = new Set(coreSwitches.map(s => s.mac));
      const edgeSwitches = switches.filter(s => !coreMacs.has(s.mac));

      // Group direct physical clients by their parent device, and guest VMs / K8s nodes by their hypervisor
      const clientsByParent = {{}};
      const vmsByHypervisorMac = {{}};
      const hypervisorMacSet = new Set(
        TOPOLOGY.clients.filter(c => c.node_type === 'hypervisor').map(c => (c.mac || '').toLowerCase())
      );

      TOPOLOGY.clients.forEach(cl => {{
        const hostMac = (cl.vm_host_mac || '').toLowerCase();
        if (hostMac && hypervisorMacSet.has(hostMac)) {{
          if (!vmsByHypervisorMac[hostMac]) vmsByHypervisorMac[hostMac] = [];
          vmsByHypervisorMac[hostMac].push(cl);
        }} else {{
          const p = cl.parent_mac || 'unattached';
          if (!clientsByParent[p]) clientsByParent[p] = [];
          clientsByParent[p].push(cl);
        }}
      }});

      const tiers = [
        gateways,
        coreSwitches.length ? coreSwitches : switches,
        coreSwitches.length ? edgeSwitches : [],
        aps
      ].filter(t => t.length > 0);

      const centerX = 640;
      const wan = ensureWanConfig();
      const isps = wan.isps || [];
      if (isps.length > 0) {{
        const ispSpacing = 285;
        const totalIspWidth = (isps.length - 1) * ispSpacing;
        const startIspX = centerX - totalIspWidth / 2;
        isps.forEach((isp, idx) => {{
          basePositions[isp.id] = {{
            x: startIspX + idx * ispSpacing,
            y: 65
          }};
        }});
      }}

      let currentY = isps.length > 0 ? 310 : 110;

      tiers.forEach((tierNodes) => {{
        // Calculate horizontal space needed for each device in this tier including its direct clients + hosted VMs/K8s nodes
        const widths = tierNodes.map(node => {{
          const directClients = clientsByParent[node.mac] || [];
          const hasHypervisorWithVms = directClients.some(dc => (vmsByHypervisorMac[(dc.mac || '').toLowerCase()] || []).length > 0);
          let vmCols = 0;
          directClients.forEach(dc => {{
            const vms = vmsByHypervisorMac[(dc.mac || '').toLowerCase()] || [];
            vmCols += Math.min(vms.length, 3);
          }});
          const cols = Math.max(Math.min(directClients.length, 3), vmCols, hasHypervisorWithVms ? 3 : 0);
          return Math.max(360, cols * 228 + 100);
        }});
        const totalTierWidth = widths.reduce((acc, w) => acc + w, 0);
        let cursorX = centerX - totalTierWidth / 2;

        let maxClientRowsInTier = 0;
        let maxVmRowsInTier = 0;

        tierNodes.forEach((node, idx) => {{
          const slotW = widths[idx];
          const nodeX = cursorX + slotW / 2;
          basePositions[node.mac] = {{ x: nodeX, y: currentY }};

          const clList = clientsByParent[node.mac] || [];
          // If this is a gateway with 1-2 direct clients (e.g. DNS), place them to the side of the gateway
          // so they don't sit directly on top of the vertical trunk cable to the Core Switch.
          if (node.role === 'gateway' && clList.length > 0 && clList.length <= 2) {{
            clList.forEach((cl, cIdx) => {{
              const side = cIdx % 2 === 0 ? -1 : 1;
              basePositions[cl.id] = {{
                x: nodeX + side * 285,
                y: currentY + 10
              }};
            }});
          }} else {{
            // Separate regular endpoints from Hypervisors that host VMs so VMs never collide with endpoint rows
            const regularClients = clList.filter(c => (vmsByHypervisorMac[(c.mac || '').toLowerCase()] || []).length === 0);
            const hypClients = clList.filter(c => (vmsByHypervisorMac[(c.mac || '').toLowerCase()] || []).length > 0);

            const maxCols = 3;
            const regRows = Math.ceil(regularClients.length / maxCols);
            const hypRows = hypClients.length > 0 ? 1 : 0;
            const totalClRows = regRows + hypRows;
            if (totalClRows > maxClientRowsInTier) maxClientRowsInTier = totalClRows;

            regularClients.forEach((cl, cIdx) => {{
              const row = Math.floor(cIdx / maxCols);
              const col = cIdx % maxCols;
              const itemsInThisRow = Math.min(maxCols, regularClients.length - row * maxCols);
              const rowWidth = (itemsInThisRow - 1) * 224;
              const clX = nodeX - rowWidth / 2 + col * 224;
              const clY = currentY + 165 + row * 102;
              basePositions[cl.id] = {{ x: clX, y: clY }};
            }});

            hypClients.forEach((cl, hIdx) => {{
              const hypRowY = currentY + 165 + regRows * 106 + hIdx * 225;
              const clX = nodeX + (hIdx % 2 === 0 ? 0 : 260);
              basePositions[cl.id] = {{ x: clX, y: hypRowY }};

              const hostedVms = vmsByHypervisorMac[(cl.mac || '').toLowerCase()] || [];
              if (hostedVms.length > 0) {{
                const vmRows = Math.ceil(hostedVms.length / 3);
                if (vmRows > maxVmRowsInTier) maxVmRowsInTier = vmRows;
                hostedVms.forEach((vm, vIdx) => {{
                  const vRow = Math.floor(vIdx / 3);
                  const vCol = vIdx % 3;
                  const vItems = Math.min(3, hostedVms.length - vRow * 3);
                  const vRowW = (vItems - 1) * 224;
                  basePositions[vm.id] = {{
                    x: clX - vRowW / 2 + vCol * 224,
                    y: hypRowY + 120 + vRow * 102
                  }};
                }});
              }}
            }});
          }}

          cursorX += slotW;
        }});

        // Advance Y to the next infrastructure tier past any client + VM/K8s rows on the current tier
        currentY += 235 + maxClientRowsInTier * 106 + maxVmRowsInTier * 112;
      }});

      // Place any unattached clients neatly at the bottom
      const unattached = clientsByParent['unattached'] || [];
      unattached.forEach((cl, idx) => {{
        basePositions[cl.id] = {{
          x: 240 + (idx % 5) * 215,
          y: currentY + Math.floor(idx / 5) * 96
        }};
      }});

      // Run collision solver across all blocks to guarantee zero overlap
      resolveCollisionsInMap(basePositions);

      layerNodePositions = {{ all: basePositions }};
    }}

    function savePositions() {{
      try {{
        localStorage.setItem('unifi_vlan_map_positions_v5', JSON.stringify(layerNodePositions));
      }} catch (e) {{}}
    }}

    function loadSavedPositions() {{
      try {{
        const raw = localStorage.getItem('unifi_vlan_map_positions_v5');
        if (raw) {{
          const parsed = JSON.parse(raw);
          if (parsed && parsed.all) {{
            Object.keys(parsed).forEach(k => {{
              layerNodePositions[k] = Object.assign({{}}, layerNodePositions.all, parsed[k]);
              resolveCollisionsInMap(layerNodePositions[k]);
            }});
          }}
        }}
      }} catch (e) {{}}
    }}

    function resetBlockPositions() {{
      try {{
        localStorage.removeItem('unifi_vlan_map_positions_v5');
      }} catch (e) {{}}
      computeDefaultHierarchicalLayout();
      renderAll();
    }}

    function switchView(viewName) {{
      currentView = viewName;
      document.querySelectorAll('.view-tab').forEach(btn => btn.classList.remove('active'));
      document.getElementById('tab-' + viewName).classList.add('active');

      document.getElementById('topology-svg').style.display = viewName === 'topology' ? 'block' : 'none';
      document.getElementById('canvas-zoom-controls').style.display = viewName === 'topology' ? 'flex' : 'none';
      document.getElementById('stacked-layers-view').style.display = viewName === 'stacked' ? 'block' : 'none';
      document.getElementById('matrix-view').style.display = viewName === 'matrix' ? 'block' : 'none';
      document.getElementById('planning-view').style.display = viewName === 'planning' ? 'block' : 'none';
      document.getElementById('compute-view').style.display = viewName === 'compute' ? 'block' : 'none';
      document.getElementById('export-view').style.display = viewName === 'export' ? 'block' : 'none';
      document.getElementById('capacity-view').style.display = viewName === 'capacity' ? 'block' : 'none';
      document.getElementById('design-view').style.display = viewName === 'design' ? 'block' : 'none';

      renderAll();
    }}

    function selectAllLayers() {{
      selectedVlanId = null;
      renderAll();
    }}

    function toggleVlanLayer(vlanId) {{
      if (selectedVlanId === vlanId) {{
        selectedVlanId = null;
      }} else {{
        selectedVlanId = vlanId;
      }}
      renderAll();
    }}

    function getVlanById(vlanId) {{
      return TOPOLOGY.vlans.find(v => v.vlan_id === vlanId) || {{
        vlan_id: vlanId,
        name: 'VLAN ' + vlanId,
        color: '#64748b',
        subnet: ''
      }};
    }}

    function renderAll() {{
      recomputeTopologyLayersAndLinks();
      updateTopCounters();
      renderVlanSidebar();
      renderBanner();
      if (currentView === 'topology') {{
        renderTopologySvg();
      }} else if (currentView === 'stacked') {{
        renderStackedPlanes();
      }} else if (currentView === 'matrix') {{
        renderPortMatrix();
      }} else if (currentView === 'planning') {{
        renderPlanningStudio();
      }} else if (currentView === 'compute') {{
        renderComputeK8sView();
      }} else if (currentView === 'export') {{
        renderExportDocsView();
      }} else if (currentView === 'capacity') {{
        renderCapacityCalculator();
      }} else if (currentView === 'design') {{
        renderDesignCenter();
      }}
      renderInspector();
    }}

    function renderBanner() {{
      const banner = document.getElementById('active-layer-banner');
      const hint = document.getElementById('drag-hint-pill');
      const wan = ensureWanConfig();
      const activeIsp = getActiveWanIsp();
      const inFailover = isFailoverModeActive();
      const allowedClientsCount = TOPOLOGY.clients.filter(c => doesEntityGetInternetInFailover(c, false, activeIsp)).length;
      const blockedClientsCount = TOPOLOGY.clients.length - allowedClientsCount;

      const wanSummaryHtml = activeIsp
        ? (inFailover
            ? ` &bull; <span style="background:rgba(239,68,68,0.18); border:1px solid #ef4444; color:#fca5a5; padding:1px 7px; border-radius:4px; font-weight:800;">🚨 FAILOVER ACTIVE: ${{activeIsp.wan_id}} (${{activeIsp.name}}) &bull; 🌐 ${{allowedClientsCount}} Allowed / 🚫 ${{blockedClientsCount}} Cut Off</span>`
            : ` &bull; <span style="color:#34d399; font-weight:700;">🌐 WAN: ${{activeIsp.wan_id}} (${{activeIsp.name}} • ${{wan.isps.length}}/${{wan.max_supported_isps}} ISPs)</span>`)
        : '';

      if (selectedVlanId === null) {{
        banner.innerHTML = `Active Layer: <span style="color:#60a5fa">All VLANs Combined (${{TOPOLOGY.vlans.length}} Layers)</span>${{wanSummaryHtml}}`;
        if (hint) hint.innerHTML = '&#x2725; Drag any block to move it';
      }} else {{
        const v = getVlanById(selectedVlanId);
        const layer = TOPOLOGY.vlan_layers[selectedVlanId] || {{}};
        const vlanAllowedOnWan = !activeIsp || (activeIsp.allowed_vlans || []).includes(selectedVlanId);
        const vlanWanBadge = vlanAllowedOnWan
          ? `<span style="color:#34d399; font-weight:700;">🌐 WAN Allowed</span>`
          : `<span style="color:#f87171; font-weight:800;">🚫 Blocked on ${{activeIsp ? activeIsp.wan_id : 'Failover'}}</span>`;
        banner.innerHTML = `
          Active Layer:
          <span class="vlan-badge" style="--vlan-color:${{v.color}}">VLAN ${{v.vlan_id}}</span>
          <strong style="color:${{v.color}}">${{v.name}}</strong>
          <span style="color:var(--text-secondary)">(${{v.subnet}}) &bull; ${{layer.native_port_count || 0}} Native, ${{layer.tagged_port_count || 0}} Tagged, <span style="color:#f87171">${{layer.blocked_port_count || 0}} Blocked</span> &bull; ${{vlanWanBadge}}</span>
        `;
        if (hint) hint.innerHTML = `&#x1F512; Only blocks utilizing VLAN ${{v.vlan_id}} can be moved`;
      }}
    }}

    function renderVlanSidebar() {{
      const container = document.getElementById('vlan-layer-list');
      container.innerHTML = '';

      TOPOLOGY.vlans.forEach(vlan => {{
        const layer = TOPOLOGY.vlan_layers[vlan.vlan_id] || {{}};
        const isSelected = selectedVlanId === vlan.vlan_id;
        const isDimmed = selectedVlanId !== null && !isSelected;

        const card = document.createElement('div');
        card.className = `vlan-card ${{isSelected ? 'active-layer' : ''}} ${{isDimmed ? 'inactive-layer' : ''}}`;
        card.style.setProperty('--vlan-color', vlan.color);
        card.onclick = () => toggleVlanLayer(vlan.vlan_id);

        card.innerHTML = `
          <div class="vlan-card-top">
            <div class="vlan-title">
              <span class="vlan-badge" style="--vlan-color:${{vlan.color}}">VLAN ${{vlan.vlan_id}}</span>
              <span>${{vlan.name}}</span>
            </div>
            ${{vlan.isolated ? '<span style="font-size:10px; color:#f59e0b; font-weight:700;">ISOLATED</span>' : ''}}
          </div>
          <div class="vlan-subnet">${{vlan.subnet}} ${{(vlan.domain_name ? '&bull; ' + vlan.domain_name : '')}}</div>
          <div class="vlan-metrics">
            <div class="metric-box native">
              <span>${{layer.native_port_count || 0}}</span>
              Native
            </div>
            <div class="metric-box tagged">
              <span>${{layer.tagged_port_count || 0}}</span>
              Tagged
            </div>
            <div class="metric-box blocked">
              <span>${{layer.blocked_port_count || 0}}</span>
              Blocked
            </div>
            <div class="metric-box">
              <span>${{layer.client_count || 0}}</span>
              Clients
            </div>
          </div>
        `;
        container.appendChild(card);
      }});
    }}

    function formatLinkSpeed(mbps) {{
      const s = Number(mbps) || 0;
      if (s >= 1000) {{
        const g = s / 1000;
        return (Number.isInteger(g) ? g : g.toFixed(1)) + 'G';
      }}
      if (s > 0) return s + 'M';
      return 'WiFi';
    }}

    function shortMediumLabel(med) {{
      const m = (med || '').toUpperCase();
      if (m.includes('SFP28') || m.includes('25G')) return 'SFP28 25G';
      if (m.includes('QSFP')) return 'QSFP+ Fiber';
      if (m.includes('DAC') || m.includes('TWINAX')) return 'SFP+ DAC';
      if (m.includes('SFP') || m.includes('FIBER')) return 'SFP+ Fiber';
      if (m.includes('VIRTIO') || m.includes('VSWITCH') || m.includes('VMBR')) return 'VirtIO vSwitch';
      if (m.includes('WIFI 7')) return 'WiFi 7 MLO';
      if (m.includes('6E') || m.includes('6GHZ')) return 'WiFi 6E 6GHz';
      if (m.includes('5GHZ') || m.includes('WIFI 6')) return 'WiFi 6 5GHz';
      if (m.includes('2.4GHZ') || m.includes('WIFI 4')) return 'WiFi 2.4GHz';
      if (m.includes('CAT6A') || m.includes('2.5G') || m.includes('10GBASE-T')) return 'Cat6A RJ45';
      if (m.includes('CAT5E') || m.includes('100BASE')) return 'Cat5e Copper';
      if (m.includes('POE')) return 'Cat6 PoE+';
      return 'Cat6 RJ45';
    }}

    function getLinkTypeStyle(link) {{
      const med = (link.medium || '').toUpperCase();
      const spd = Number(link.speed) || 0;
      if (link.kind === 'wireless_client' || med.includes('WIFI')) {{
        return {{ key: 'wireless', label: 'WiFi', color: '#ec4899', dash: '4,4' }};
      }}
      if (link.kind === 'vm_guest_link' || med.includes('VIRTIO') || med.includes('VSWITCH') || med.includes('VMBR')) {{
        return {{ key: 'virtual', label: 'vSwitch', color: '#a855f7', dash: '5,3' }};
      }}
      if (med.includes('SFP') || med.includes('QSFP') || med.includes('FIBER') || med.includes('DAC') || med.includes('TWINAX') || spd >= 10000) {{
        return {{ key: 'fiber', label: 'Fiber/SFP+', color: '#06b6d4', dash: '' }};
      }}
      return {{ key: 'copper', label: 'Copper', color: '#3b82f6', dash: '' }};
    }}

    function rectsOverlapArea(a, b) {{
      const ox = Math.max(0, Math.min(a.x2, b.x2) - Math.max(a.x1, b.x1));
      const oy = Math.max(0, Math.min(a.y2, b.y2) - Math.max(a.y1, b.y1));
      return ox * oy;
    }}

    function resolveLinkPillOverlaps(positions, pillDescriptors, showClients) {{
      if (!pillDescriptors || pillDescriptors.length === 0) return;

      const occupied = [];
      const wan = ensureWanConfig();
      (wan.isps || []).forEach(isp => {{
        const p = positions[isp.id];
        if (p) occupied.push({{ x1: p.x - 98, y1: p.y - 40, x2: p.x + 98, y2: p.y + 40 }});
      }});
      TOPOLOGY.devices.forEach(dev => {{
        const p = positions[dev.mac];
        if (p) occupied.push({{ x1: p.x - 112, y1: p.y - 49, x2: p.x + 112, y2: p.y + 49 }});
      }});
      if (showClients) {{
        TOPOLOGY.clients.forEach(cl => {{
          const p = positions[cl.id];
          if (!p) return;
          const isSpecial = (cl.node_type || 'endpoint') !== 'endpoint';
          const hw = (isSpecial ? 164 : 146) / 2 + 6;
          const hh = (isSpecial ? 56 : 46) / 2 + 6;
          occupied.push({{ x1: p.x - hw, y1: p.y - hh, x2: p.x + hw, y2: p.y + hh }});
        }});
      }}

      pillDescriptors.forEach(item => {{
        const dx = item.dstPos.x - item.srcPos.x;
        const dy = item.dstPos.y - item.srcPos.y;
        const len = Math.hypot(dx, dy) || 1;
        const nx = -dy / len;
        const ny = dx / len;

        const baseT = item.tFrac !== undefined ? item.tFrac : 0.5;
        const tCandidates = [baseT, 0.35, 0.65, 0.25, 0.75, 0.42, 0.58];
        const perpCandidates = [0, 26, -26, 48, -48, 72, -72, 96, -96];

        let bestCx = item.srcPos.x + dx * baseT;
        let bestCy = item.srcPos.y + dy * baseT;
        let bestT = baseT;
        let bestPerp = 0;
        let bestArea = Infinity;

        outer:
        for (const perp of perpCandidates) {{
          for (const t of tCandidates) {{
            const cx = item.srcPos.x + dx * t + nx * perp;
            const cy = item.srcPos.y + dy * t + ny * perp;
            const candRect = {{
              x1: cx - item.boxW / 2 - 4,
              y1: cy - item.boxH / 2 - 4,
              x2: cx + item.boxW / 2 + 4,
              y2: cy + item.boxH / 2 + 4
            }};
            let totalArea = 0;
            for (const occ of occupied) {{
              totalArea += rectsOverlapArea(candRect, occ);
              if (totalArea >= bestArea) break;
            }}
            if (totalArea < bestArea) {{
              bestArea = totalArea;
              bestCx = cx;
              bestCy = cy;
              bestT = t;
              bestPerp = perp;
              if (totalArea === 0) break outer;
            }}
          }}
        }}

        item.pillRect.setAttribute('x', bestCx - item.boxW / 2);
        item.pillRect.setAttribute('y', bestCy - item.boxH / 2);
        item.pillRect.setAttribute('data-t-frac', String(bestT));
        item.pillRect.setAttribute('data-perp-px', String(bestPerp));
        if (item.typeBar) {{
          item.typeBar.setAttribute('x', bestCx - item.boxW / 2 + 1.5);
          item.typeBar.setAttribute('y', bestCy - item.boxH / 2 + 2);
        }}
        if (item.t1) {{
          item.t1.setAttribute('x', bestCx + (item.typeBar ? 2 : 0));
          item.t1.setAttribute('y', item.t2 ? (bestCy - 3) : (bestCy + 3.5));
        }}
        if (item.t2) {{
          item.t2.setAttribute('x', bestCx + (item.typeBar ? 2 : 0));
          item.t2.setAttribute('y', bestCy + 9.5);
        }}

        occupied.push({{
          x1: bestCx - item.boxW / 2 - 3,
          y1: bestCy - item.boxH / 2 - 3,
          x2: bestCx + item.boxW / 2 + 3,
          y2: bestCy + item.boxH / 2 + 3
        }});
      }});
    }}

    function clipSvgGroup(g, w, h, rx = 10) {{
      const clipId = 'clip_' + Math.random().toString(36).slice(2, 11);
      const cp = document.createElementNS('http://www.w3.org/2000/svg', 'clipPath');
      cp.setAttribute('id', clipId);
      const r = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
      r.setAttribute('width', String(w));
      r.setAttribute('height', String(h));
      r.setAttribute('rx', String(rx));
      cp.appendChild(r);
      g.appendChild(cp);
      g.setAttribute('clip-path', `url(#${{clipId}})`);
    }}

    function renderTopologySvg() {{
      const vpGroup = document.getElementById('viewport-group');
      vpGroup.setAttribute('transform', `translate(${{transform.x}}, ${{transform.y}}) scale(${{transform.k}})`);

      const linksLayer = document.getElementById('links-layer');
      const linkPillsLayer = document.getElementById('link-pills-layer');
      const nodesLayer = document.getElementById('nodes-layer');
      linksLayer.innerHTML = '';
      if (linkPillsLayer) linkPillsLayer.innerHTML = '';
      nodesLayer.innerHTML = '';

      const positions = getCurrentPositionsMap();
      const showClients = document.getElementById('toggle-clients').checked;
      const showBlocked = document.getElementById('toggle-blocked-links').checked;
      const showIsoTruncEl = document.getElementById('toggle-isolated-truncation');
      const showIsoTrunc = showIsoTruncEl ? showIsoTruncEl.checked : true;

      // 1. Draw Links (with Speed, Medium, Throughput Bottleneck, Dedicated Isolated Lines & VLAN Truncation)
      const pillDescriptors = [];
      TOPOLOGY.links.forEach(link => {{
        if (!showClients && (link.kind === 'wired_client' || link.kind === 'wireless_client' || link.kind === 'vm_guest_link')) {{
          return;
        }}

        const srcPos = positions[link.source];
        const dstPos = positions[link.target];
        if (!srcPos || !dstPos) return;

        const spd = Number(link.speed) || 1000;
        let baseWidth = spd >= 10000 ? 3.6 : (spd >= 2500 ? 2.9 : (spd >= 1000 ? 2.2 : 1.5));
        if (link.kind !== 'infrastructure') baseWidth = Math.max(1.5, baseWidth * 0.78);

        const ltStyle = getLinkTypeStyle(link);
        let strokeColor = ltStyle.color;
        let strokeWidth = baseWidth;
        let dashArray = ltStyle.dash || '';
        let opacity = 0.68;
        let statusBadgeText = '';
        let isBlockedOnLayer = false;

        if (selectedVlanId !== null) {{
          const v = getVlanById(selectedVlanId);
          const isNative = link.native_vlan === selectedVlanId;
          const isTagged = (link.tagged_vlans || []).includes(selectedVlanId);
          const isAllowed = (link.allowed_vlans || []).includes(selectedVlanId);
          const isBlocked = (link.blocked_vlans || []).includes(selectedVlanId);

          if (link.kind !== 'infrastructure') {{
            if (link.client_vlan === selectedVlanId) {{
              strokeColor = v.color;
              strokeWidth = baseWidth + 0.8;
              opacity = 1;
            }} else {{
              opacity = 0.12;
            }}
          }} else {{
            if (isNative) {{
              strokeColor = v.color;
              strokeWidth = baseWidth + 0.8;
              dashArray = '';
              statusBadgeText = `V${{selectedVlanId}} Native`;
            }} else if (isTagged || isAllowed) {{
              strokeColor = v.color;
              strokeWidth = baseWidth + 0.4;
              dashArray = '8,5';
              statusBadgeText = `V${{selectedVlanId}} Tagged`;
            }} else if (isBlocked) {{
              isBlockedOnLayer = true;
              strokeColor = '#ef4444';
              strokeWidth = 2.5;
              dashArray = '4,6';
              opacity = showBlocked ? 0.92 : 0.15;
              statusBadgeText = `TRUNCATED V${{selectedVlanId}}`;
            }}
          }}
        }} else {{
          if (link.kind === 'infrastructure') {{
            if (link.is_dedicated_isolated_line && link.dedicated_isolated_vlan) {{
              strokeColor = getVlanById(link.dedicated_isolated_vlan).color;
            }} else {{
              strokeColor = ltStyle.color;
            }}
            const dedTag = link.is_dedicated_isolated_line ? `🔒 DEDICATED V${{link.dedicated_isolated_vlan}} • ` : '';
            statusBadgeText = link.is_wireless
              ? `${{dedTag}}AirLink Mesh (${{link.allowed_vlans.length}}V)`
              : `${{dedTag}}P${{link.source_port}}→P${{link.target_port}} (${{link.allowed_vlans.length}}V)`;
          }} else if (link.kind === 'vm_guest_link') {{
            strokeColor = ltStyle.color;
          }} else {{
            strokeColor = ltStyle.color;
          }}
        }}

        const lineGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        lineGroup.style.opacity = opacity;
        lineGroup.setAttribute('data-link-src', link.source);
        lineGroup.setAttribute('data-link-dst', link.target);

        const pillGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        pillGroup.style.opacity = Math.min(1, opacity + 0.28);
        pillGroup.setAttribute('data-link-src', link.source);
        pillGroup.setAttribute('data-link-dst', link.target);

        const dx = dstPos.x - srcPos.x;
        const dy = dstPos.y - srcPos.y;
        const len = Math.hypot(dx, dy) || 1;
        const nx = -dy / len;
        const ny = dx / len;

        // If this link has a throughput bottleneck, render a subtle warning glow halo behind the cable
        if (link.is_bottleneck && opacity > 0.3) {{
          const halo = document.createElementNS('http://www.w3.org/2000/svg', 'line');
          halo.setAttribute('class', 'link-halo');
          halo.setAttribute('x1', srcPos.x);
          halo.setAttribute('y1', srcPos.y);
          halo.setAttribute('x2', dstPos.x);
          halo.setAttribute('y2', dstPos.y);
          halo.setAttribute('stroke', link.bottleneck_severity === 'critical' ? '#ef4444' : '#f59e0b');
          halo.setAttribute('stroke-width', String(strokeWidth + 5));
          halo.setAttribute('stroke-opacity', '0.24');
          halo.setAttribute('stroke-linecap', 'round');
          lineGroup.appendChild(halo);
        }}

        const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        line.setAttribute('class', 'link-main');
        line.setAttribute('x1', srcPos.x);
        line.setAttribute('y1', srcPos.y);
        line.setAttribute('x2', dstPos.x);
        line.setAttribute('y2', dstPos.y);
        line.setAttribute('stroke', strokeColor);
        line.setAttribute('stroke-width', strokeWidth);
        if (dashArray) line.setAttribute('stroke-dasharray', dashArray);
        lineGroup.appendChild(line);

        // 1A. Dedicated Parallel Lines for Fully Isolated VLANs
        if (showIsoTrunc && opacity > 0.25) {{
          const isoList = (link.isolated_vlans_carried || []).filter(vid =>
            selectedVlanId === null || selectedVlanId === vid
          );
          if (link.is_dedicated_isolated_line && isoList.length > 0) {{
            // Render dual armored parallel conduit rails around dedicated isolated VLAN links
            const isoVlanObj = getVlanById(isoList[0]);
            [-4.5, 4.5].forEach(offsetPx => {{
              const dLine = document.createElementNS('http://www.w3.org/2000/svg', 'line');
              dLine.setAttribute('class', 'link-dedicated-iso');
              dLine.setAttribute('data-perp-offset', String(offsetPx));
              dLine.setAttribute('x1', srcPos.x + nx * offsetPx);
              dLine.setAttribute('y1', srcPos.y + ny * offsetPx);
              dLine.setAttribute('x2', dstPos.x + nx * offsetPx);
              dLine.setAttribute('y2', dstPos.y + ny * offsetPx);
              dLine.setAttribute('stroke', isoVlanObj.color);
              dLine.setAttribute('stroke-width', '1.6');
              dLine.setAttribute('stroke-dasharray', '6,3,2,3');
              dLine.setAttribute('stroke-opacity', '0.95');
              lineGroup.appendChild(dLine);
            }});
          }} else if (link.kind === 'infrastructure' && isoList.length > 0) {{
            // Render one dedicated parallel offset strand per isolated VLAN carried on this trunk
            isoList.forEach((isoVid, idx) => {{
              const side = (idx % 2 === 0) ? 1 : -1;
              const tier = Math.floor(idx / 2) + 1;
              const offsetPx = side * (4.2 + tier * 3.2);
              const isoVlanObj = getVlanById(isoVid);
              const dLine = document.createElementNS('http://www.w3.org/2000/svg', 'line');
              dLine.setAttribute('class', 'link-dedicated-iso');
              dLine.setAttribute('data-perp-offset', String(offsetPx));
              dLine.setAttribute('x1', srcPos.x + nx * offsetPx);
              dLine.setAttribute('y1', srcPos.y + ny * offsetPx);
              dLine.setAttribute('x2', dstPos.x + nx * offsetPx);
              dLine.setAttribute('y2', dstPos.y + ny * offsetPx);
              dLine.setAttribute('stroke', isoVlanObj.color);
              dLine.setAttribute('stroke-width', '1.8');
              dLine.setAttribute('stroke-dasharray', '6,3,2,3');
              dLine.setAttribute('stroke-opacity', '0.92');
              lineGroup.appendChild(dLine);
            }});
          }}
        }}

        // 1B. VLAN Truncation Boundary Stop-Bar (⊣) & Pruned VLAN Badge
        const truncList = selectedVlanId !== null
          ? ((link.truncated_vlans || []).includes(selectedVlanId) ? [selectedVlanId] : [])
          : (link.truncated_vlans || []);
        if (showIsoTrunc && link.kind === 'infrastructure' && truncList.length > 0 && (showBlocked || selectedVlanId !== null)) {{
          const tFrac = 0.24;
          const tx = srcPos.x + dx * tFrac;
          const ty = srcPos.y + dy * tFrac;
          const barHalf = 10;

          const stopBar = document.createElementNS('http://www.w3.org/2000/svg', 'line');
          stopBar.setAttribute('class', 'link-trunc-bar');
          stopBar.setAttribute('data-t-frac', String(tFrac));
          stopBar.setAttribute('data-bar-half', String(barHalf));
          stopBar.setAttribute('x1', tx - nx * barHalf);
          stopBar.setAttribute('y1', ty - ny * barHalf);
          stopBar.setAttribute('x2', tx + nx * barHalf);
          stopBar.setAttribute('y2', ty + ny * barHalf);
          stopBar.setAttribute('stroke', '#fb7185');
          stopBar.setAttribute('stroke-width', '3');
          stopBar.setAttribute('stroke-linecap', 'round');
          lineGroup.appendChild(stopBar);

          const truncText = `✂ TRUNCATED: V${{truncList.join(',V')}}`;
          const tBoxW = Math.max(88, truncText.length * 5.2 + 12);
          const tBoxH = 15;

          const truncBg = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          truncBg.setAttribute('class', 'link-trunc-bg');
          truncBg.setAttribute('data-t-frac', String(tFrac));
          truncBg.setAttribute('data-box-w', String(tBoxW));
          truncBg.setAttribute('data-box-h', String(tBoxH));
          truncBg.setAttribute('x', tx - tBoxW / 2);
          truncBg.setAttribute('y', ty - tBoxH / 2);
          truncBg.setAttribute('width', String(tBoxW));
          truncBg.setAttribute('height', String(tBoxH));
          truncBg.setAttribute('rx', '4');
          truncBg.setAttribute('fill', '#4c0519');
          truncBg.setAttribute('stroke', '#fb7185');
          truncBg.setAttribute('stroke-width', '1.2');
          pillGroup.appendChild(truncBg);

          const truncLbl = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          truncLbl.setAttribute('class', 'link-trunc-txt');
          truncLbl.setAttribute('data-t-frac', String(tFrac));
          truncLbl.setAttribute('x', tx);
          truncLbl.setAttribute('y', ty + 3);
          truncLbl.setAttribute('text-anchor', 'middle');
          truncLbl.setAttribute('fill', '#ffe4e6');
          truncLbl.setAttribute('font-size', '7.8');
          truncLbl.setAttribute('font-weight', '800');
          truncLbl.textContent = truncText;
          pillGroup.appendChild(truncLbl);
        }}

        // Render Speed + Medium + Bottleneck + Isolated/Truncation Pill on Links
        const showPill = link.kind === 'infrastructure' || link.is_bottleneck || link.is_dedicated_isolated_line || opacity >= 0.65;
        if (showPill) {{
          const midX = (srcPos.x + dstPos.x) / 2;
          const midY = (srcPos.y + dstPos.y) / 2;

          const speedStr = formatLinkSpeed(link.speed);
          const medStr = shortMediumLabel(link.medium);
          const dedSuffix = (link.kind !== 'infrastructure' && link.is_dedicated_isolated_line && link.dedicated_isolated_vlan)
            ? ` • 🔒 DEDICATED V${{link.dedicated_isolated_vlan}}`
            : '';
          const topLine = link.kind === 'infrastructure'
            ? `${{speedStr}} ${{medStr}} • ${{statusBadgeText}}`
            : `${{speedStr}} ${{medStr}}${{link.source_port ? ' • P' + link.source_port : ''}}${{dedSuffix}}`;

          let bottomLine = '';
          let bnColor = '#94a3b8';
          const isoCarried = link.isolated_vlans_carried || [];
          const isoSummary = isoCarried.length ? `🔒 Iso: V${{isoCarried.join(',V')}}` : '';
          const truncSummary = (link.truncated_vlans && link.truncated_vlans.length) ? `✂ Trunc: V${{link.truncated_vlans.join(',V')}}` : '';
          const segMeta = [isoSummary, truncSummary].filter(Boolean).join(' • ');

          if (isBlockedOnLayer) {{
            bottomLine = `✂ VLAN ${{selectedVlanId}} Truncated / Pruned on Port`;
            bnColor = '#fda4af';
          }} else if (link.is_bottleneck) {{
            const icon = link.bottleneck_severity === 'critical' ? '⚠️ BOTTLENECK' : '⚡ CHOKE';
            const utilStr = link.throughput_mbps ? `${{Math.round(link.throughput_mbps)}}M (${{Math.round(link.utilization_pct || 0)}}%)` : '';
            const oversubStr = (link.oversubscription_ratio && link.oversubscription_ratio > 1.2) ? ` • ${{link.oversubscription_ratio}}:1 Oversub` : '';
            bottomLine = `${{icon}}: ${{utilStr}}${{oversubStr}}${{segMeta ? ' • ' + segMeta : ''}}`;
            bnColor = link.bottleneck_severity === 'critical' ? '#fca5a5' : '#fde68a';
          }} else if (link.kind === 'infrastructure') {{
            const tpPart = link.throughput_mbps ? `✔ ${{Math.round(link.throughput_mbps)}}M (${{Math.round(link.utilization_pct || 0)}}%)` : '✔ Optimal';
            bottomLine = segMeta ? `${{tpPart}} • ${{segMeta}}` : `${{tpPart}} • Optimal`;
            bnColor = (link.truncated_vlans && link.truncated_vlans.length) ? '#fda4af' : (isoCarried.length ? '#fcd34d' : '#6ee7b7');
          }} else if (link.is_dedicated_isolated_line && link.dedicated_isolated_vlan) {{
            bottomLine = `🔒 Dedicated Isolated VLAN ${{link.dedicated_isolated_vlan}} Line`;
            bnColor = '#fcd34d';
          }}

          const hasTwoLines = !!bottomLine;
          const maxChars = Math.max(topLine.length, bottomLine.length);
          const boxW = Math.max(link.kind === 'infrastructure' ? 132 : 100, maxChars * 5.4 + 20);
          const boxH = hasTwoLines ? 29 : 18;

          const pillBg = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          pillBg.setAttribute('class', 'link-main-pill');
          pillBg.setAttribute('x', midX - boxW / 2);
          pillBg.setAttribute('y', midY - boxH / 2);
          pillBg.setAttribute('width', boxW);
          pillBg.setAttribute('height', boxH);
          pillBg.setAttribute('rx', 5);
          pillBg.setAttribute(
            'fill',
            isBlockedOnLayer
              ? '#450a0a'
              : (link.is_bottleneck ? (link.bottleneck_severity === 'critical' ? '#3b0712' : '#3b2106') : '#0f172ae6')
          );
          pillBg.setAttribute(
            'stroke',
            isBlockedOnLayer
              ? '#ef4444'
              : (link.is_bottleneck ? (link.bottleneck_severity === 'critical' ? '#ef4444' : '#f59e0b') : strokeColor)
          );
          pillBg.setAttribute('stroke-width', link.is_bottleneck ? '1.6' : '1.1');
          pillBg.setAttribute('data-box-w', boxW);
          pillBg.setAttribute('data-box-h', boxH);
          pillGroup.appendChild(pillBg);

          const typeBar = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          typeBar.setAttribute('class', 'pill-type-bar');
          typeBar.setAttribute('x', midX - boxW / 2 + 1.5);
          typeBar.setAttribute('y', midY - boxH / 2 + 2);
          typeBar.setAttribute('width', '3.5');
          typeBar.setAttribute('height', String(boxH - 4));
          typeBar.setAttribute('rx', '1.5');
          typeBar.setAttribute('fill', ltStyle.color);
          pillGroup.appendChild(typeBar);

          const t1 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          t1.setAttribute('class', 'pill-line-1');
          t1.setAttribute('x', midX + 2);
          t1.setAttribute('y', hasTwoLines ? (midY - 3) : (midY + 3.5));
          t1.setAttribute('text-anchor', 'middle');
          t1.setAttribute('fill', '#f8fafc');
          t1.setAttribute('font-size', link.kind === 'infrastructure' ? '9.2' : '8.4');
          t1.setAttribute('font-weight', '700');
          t1.textContent = topLine;
          pillGroup.appendChild(t1);

          let t2 = null;
          if (hasTwoLines) {{
            t2 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
            t2.setAttribute('class', 'pill-line-2');
            t2.setAttribute('x', midX + 2);
            t2.setAttribute('y', midY + 9.5);
            t2.setAttribute('text-anchor', 'middle');
            t2.setAttribute('fill', bnColor);
            t2.setAttribute('font-size', '8.2');
            t2.setAttribute('font-weight', '800');
            t2.textContent = bottomLine;
            pillGroup.appendChild(t2);
          }}

          pillDescriptors.push({{
            pillRect: pillBg,
            typeBar,
            t1,
            t2,
            srcPos,
            dstPos,
            boxW,
            boxH,
            tFrac: 0.5
          }});

          if (link.bottleneck_reason) {{
            const titleEl = document.createElementNS('http://www.w3.org/2000/svg', 'title');
            const isoInfo = (link.isolated_vlans_carried && link.isolated_vlans_carried.length)
              ? `\nDedicated/Carried Isolated VLANs: V${{link.isolated_vlans_carried.join(', V')}}`
              : '';
            const truncInfo = (link.truncated_vlans && link.truncated_vlans.length)
              ? `\nTruncated (Pruned) VLANs at Link Boundary: V${{link.truncated_vlans.join(', V')}}`
              : '';
            titleEl.textContent = `${{link.source_name}} → ${{link.target_name}}\nSpeed: ${{formatLinkSpeed(link.speed)}} (${{link.medium}})\nThroughput: ${{link.throughput_mbps || 0}} Mbps (${{link.utilization_pct || 0}}%)\nAnalysis: ${{link.bottleneck_reason}}${{isoInfo}}${{truncInfo}}`;
            pillGroup.appendChild(titleEl);
          }}
        }}

        linksLayer.appendChild(lineGroup);
        if (linkPillsLayer && pillGroup.childNodes.length > 0) {{
          linkPillsLayer.appendChild(pillGroup);
        }}
      }});

      const wan = ensureWanConfig();
      const activeWanIsp = getActiveWanIsp();
      const inFailover = isFailoverModeActive();
      const gwDevice = TOPOLOGY.devices.find(d => d.role === 'gateway') || TOPOLOGY.devices[0];

      // 1.5 Draw Multi-ISP WAN Uplink Connections & Draggable ISP Blocks (Max Supported ISPs: 8)
      (wan.isps || []).forEach((isp, ispIdx) => {{
        const ispPos = positions[isp.id];
        if (!ispPos) return;
        const targetGw = TOPOLOGY.devices.find(d => d.mac === (isp.gateway_mac || '').toLowerCase()) || gwDevice;
        const gwPos = targetGw ? positions[targetGw.mac] : null;

        const isThisActive = activeWanIsp && activeWanIsp.id === isp.id;
        const isPrimaryFailed = inFailover && isp.role === 'primary';
        const allowsSelectedVlan = selectedVlanId === null || (isp.allowed_vlans || []).includes(selectedVlanId);

        if (gwPos) {{
          const wanLinkG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
          wanLinkG.setAttribute('data-link-src', isp.id);
          wanLinkG.setAttribute('data-link-dst', targetGw.mac);
          wanLinkG.style.opacity = (selectedVlanId !== null && !allowsSelectedVlan) ? '0.22' : '0.72';

          const wanPillG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
          wanPillG.setAttribute('data-link-src', isp.id);
          wanPillG.setAttribute('data-link-dst', targetGw.mac);
          wanPillG.style.opacity = (selectedVlanId !== null && !allowsSelectedVlan) ? '0.22' : '0.98';

          const wanLine = document.createElementNS('http://www.w3.org/2000/svg', 'line');
          wanLine.setAttribute('class', 'link-main');
          wanLine.setAttribute('x1', ispPos.x);
          wanLine.setAttribute('y1', ispPos.y);
          wanLine.setAttribute('x2', gwPos.x);
          wanLine.setAttribute('y2', gwPos.y);
          wanLine.setAttribute('stroke', isPrimaryFailed ? '#ef4444' : (isThisActive ? '#10b981' : '#f59e0b'));
          wanLine.setAttribute('stroke-width', isThisActive ? '3.4' : '2.1');
          if (!isThisActive || isPrimaryFailed) {{
            wanLine.setAttribute('stroke-dasharray', isPrimaryFailed ? '3,5' : '7,5');
          }}
          wanLinkG.appendChild(wanLine);

          const wanTFrac = ispIdx % 2 === 0 ? 0.36 : 0.66;
          const midX = ispPos.x + (gwPos.x - ispPos.x) * wanTFrac;
          const midY = ispPos.y + (gwPos.y - ispPos.y) * wanTFrac;
          const topTxt = `${{isp.wan_id}}→P${{isp.gateway_port || '?'}} • ${{formatLinkSpeed(isp.speed_down_mbps)}}/${{formatLinkSpeed(isp.speed_up_mbps)}}`;
          const botTxt = isPrimaryFailed
            ? '🔴 OUTAGE (FAILED OVER)'
            : (isThisActive ? `🟢 ACTIVE WAN (${{isp.latency_ms || 9}}ms)` : `🟡 STANDBY TIER ${{isp.priority}}`);
          const pillW = Math.max(122, Math.max(topTxt.length, botTxt.length) * 5.2 + 14);
          const pillH = 26;

          const wanColor = isPrimaryFailed ? '#ef4444' : (isThisActive ? '#10b981' : '#f59e0b');
          const pillRect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          pillRect.setAttribute('class', 'link-main-pill');
          pillRect.setAttribute('data-t-frac', String(wanTFrac));
          pillRect.setAttribute('x', midX - pillW / 2);
          pillRect.setAttribute('y', midY - pillH / 2);
          pillRect.setAttribute('width', pillW);
          pillRect.setAttribute('height', pillH);
          pillRect.setAttribute('rx', '5');
          pillRect.setAttribute('fill', isPrimaryFailed ? '#450a0a' : (isThisActive ? '#064e3b' : '#1e293b'));
          pillRect.setAttribute('stroke', wanColor);
          pillRect.setAttribute('stroke-width', '1.3');
          pillRect.setAttribute('data-box-w', pillW);
          pillRect.setAttribute('data-box-h', pillH);
          wanPillG.appendChild(pillRect);

          const wanTypeBar = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          wanTypeBar.setAttribute('class', 'pill-type-bar');
          wanTypeBar.setAttribute('x', midX - pillW / 2 + 1.5);
          wanTypeBar.setAttribute('y', midY - pillH / 2 + 2);
          wanTypeBar.setAttribute('width', '3.5');
          wanTypeBar.setAttribute('height', String(pillH - 4));
          wanTypeBar.setAttribute('rx', '1.5');
          wanTypeBar.setAttribute('fill', wanColor);
          wanPillG.appendChild(wanTypeBar);

          const t1 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          t1.setAttribute('class', 'pill-line-1');
          t1.setAttribute('x', midX + 2);
          t1.setAttribute('y', midY - 2.5);
          t1.setAttribute('text-anchor', 'middle');
          t1.setAttribute('fill', '#f8fafc');
          t1.setAttribute('font-size', '8.5');
          t1.setAttribute('font-weight', '700');
          t1.textContent = topTxt;
          wanPillG.appendChild(t1);

          const t2 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          t2.setAttribute('class', 'pill-line-2');
          t2.setAttribute('x', midX + 2);
          t2.setAttribute('y', midY + 8.5);
          t2.setAttribute('text-anchor', 'middle');
          t2.setAttribute('fill', isPrimaryFailed ? '#fca5a5' : (isThisActive ? '#6ee7b7' : '#fde68a'));
          t2.setAttribute('font-size', '8');
          t2.setAttribute('font-weight', '800');
          t2.textContent = botTxt;
          wanPillG.appendChild(t2);

          pillDescriptors.push({{
            pillRect,
            typeBar: wanTypeBar,
            t1,
            t2,
            srcPos: ispPos,
            dstPos: gwPos,
            boxW: pillW,
            boxH: pillH,
            tFrac: wanTFrac
          }});

          linksLayer.appendChild(wanLinkG);
          if (linkPillsLayer) linkPillsLayer.appendChild(wanPillG);
        }}

        // Draw ISP Cloud / WAN Node Block
        const canMoveIsp = selectedVlanId === null || allowsSelectedVlan;
        const ispG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        ispG.setAttribute('class', canMoveIsp ? 'draggable-node' : 'locked-node');
        ispG.setAttribute('data-node-id', isp.id);
        ispG.setAttribute('data-offset-x', '92');
        ispG.setAttribute('data-offset-y', '34');
        ispG.setAttribute('transform', `translate(${{ispPos.x - 92}}, ${{ispPos.y - 34}})`);
        ispG.style.opacity = (selectedVlanId !== null && !allowsSelectedVlan) ? '0.25' : '1';

        attachSvgNodeDrag(ispG, isp.id, canMoveIsp, () => {{
          if (isp.role === 'primary') {{
            setSimulatedFailoverState('normal');
          }} else {{
            setSimulatedFailoverState(wan.active_failover_state === isp.id ? 'normal' : isp.id);
          }}
        }});

        const ispRect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        ispRect.setAttribute('width', '184');
        ispRect.setAttribute('height', '68');
        ispRect.setAttribute('rx', '10');
        ispRect.setAttribute('fill', isPrimaryFailed ? '#2a0a12' : (isThisActive ? '#052e24' : '#0f172a'));
        ispRect.setAttribute('stroke', isPrimaryFailed ? '#ef4444' : (isThisActive ? '#10b981' : '#f59e0b'));
        ispRect.setAttribute('stroke-width', isThisActive ? '2.5' : '1.6');
        ispG.appendChild(ispRect);
        clipSvgGroup(ispG, 184, 68, 10);

        const wanBadge = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        wanBadge.setAttribute('x', '8');
        wanBadge.setAttribute('y', '7');
        wanBadge.setAttribute('width', '46');
        wanBadge.setAttribute('height', '14');
        wanBadge.setAttribute('rx', '4');
        wanBadge.setAttribute('fill', isPrimaryFailed ? '#dc2626' : (isThisActive ? '#059669' : '#d97706'));
        ispG.appendChild(wanBadge);

        const wanBadgeTxt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        wanBadgeTxt.setAttribute('x', '31');
        wanBadgeTxt.setAttribute('y', '17');
        wanBadgeTxt.setAttribute('text-anchor', 'middle');
        wanBadgeTxt.setAttribute('fill', '#ffffff');
        wanBadgeTxt.setAttribute('font-size', '8.5');
        wanBadgeTxt.setAttribute('font-weight', '800');
        wanBadgeTxt.textContent = isp.wan_id;
        ispG.appendChild(wanBadgeTxt);

        const stateTxt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        stateTxt.setAttribute('x', '176');
        stateTxt.setAttribute('y', '17');
        stateTxt.setAttribute('text-anchor', 'end');
        stateTxt.setAttribute('fill', isPrimaryFailed ? '#fca5a5' : (isThisActive ? '#6ee7b7' : '#fcd34d'));
        stateTxt.setAttribute('font-size', '8.2');
        stateTxt.setAttribute('font-weight', '800');
        stateTxt.textContent = isPrimaryFailed ? 'OUTAGE' : (isThisActive ? 'ACTIVE WAN' : 'CLICK → FAILOVER');
        ispG.appendChild(stateTxt);

        const ispTitle = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        ispTitle.setAttribute('x', '8');
        ispTitle.setAttribute('y', '34');
        ispTitle.setAttribute('fill', '#f8fafc');
        ispTitle.setAttribute('font-size', '11');
        ispTitle.setAttribute('font-weight', '700');
        ispTitle.textContent = isp.name.length > 23 ? isp.name.slice(0, 22) + '…' : isp.name;
        ispG.appendChild(ispTitle);

        const ispSub = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        ispSub.setAttribute('x', '8');
        ispSub.setAttribute('y', '47');
        ispSub.setAttribute('fill', '#93c5fd');
        ispSub.setAttribute('font-size', '9');
        ispSub.textContent = `${{formatLinkSpeed(isp.speed_down_mbps)}}↓/${{formatLinkSpeed(isp.speed_up_mbps)}}↑ • ${{isp.public_ip || 'DHCP'}}`;
        ispG.appendChild(ispSub);

        const ispPolicyTxt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        ispPolicyTxt.setAttribute('x', '8');
        ispPolicyTxt.setAttribute('y', '60');
        ispPolicyTxt.setAttribute('fill', '#cbd5e1');
        ispPolicyTxt.setAttribute('font-size', '8.2');
        const allowedVlanStr = (isp.allowed_vlans || []).length === TOPOLOGY.vlans.length
          ? 'All VLANs'
          : `V${{(isp.allowed_vlans || []).join(',V')}}`;
        ispPolicyTxt.textContent = `Failover Allow: ${{allowedVlanStr}} (${{(isp.allowed_device_tiers || []).join('+')}})`;
        ispG.appendChild(ispPolicyTxt);

        nodesLayer.appendChild(ispG);
      }});

      // 2. Draw Infrastructure Device Nodes (Draggable)
      TOPOLOGY.devices.forEach(dev => {{
        const pos = positions[dev.mac];
        if (!pos) return;

        const isSelected = selectedNodeId === dev.mac;
        const devHasInternet = doesEntityGetInternetInFailover(dev, true, activeWanIsp);
        let hasActiveVlan = true;
        let nativeCount = 0;
        let taggedCount = 0;
        let blockedCount = 0;

        dev.ports.forEach(p => {{
          if (p.mode === 'wan') return;
          if (selectedVlanId !== null) {{
            if (p.native_vlan === selectedVlanId) nativeCount++;
            else if ((p.tagged_vlans || []).includes(selectedVlanId)) taggedCount++;
            else if ((p.blocked_vlans || []).includes(selectedVlanId)) blockedCount++;
          }} else {{
            if ((p.blocked_vlans || []).length > 0) blockedCount++;
          }}
        }});

        if (selectedVlanId !== null) {{
          hasActiveVlan = (nativeCount + taggedCount) > 0 || (dev.vaps || []).some(v => v.vlan_id === selectedVlanId);
        }}

        const canMoveDev = selectedVlanId === null || hasActiveVlan;
        const nodeG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        nodeG.setAttribute('class', canMoveDev ? 'draggable-node' : 'locked-node');
        nodeG.setAttribute('data-node-id', dev.mac);
        nodeG.setAttribute('data-offset-x', '105');
        nodeG.setAttribute('data-offset-y', '42');
        nodeG.setAttribute('transform', `translate(${{pos.x - 105}}, ${{pos.y - 42}})`);
        nodeG.style.opacity = (selectedVlanId !== null && !hasActiveVlan) ? '0.28' : '1';

        attachSvgNodeDrag(nodeG, dev.mac, canMoveDev, () => {{
          selectedNodeId = dev.mac;
          selectedPortIdx = null;
          renderAll();
        }});

        const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        rect.setAttribute('width', '210');
        rect.setAttribute('height', '86');
        rect.setAttribute('rx', '10');
        rect.setAttribute('fill', (!devHasInternet && inFailover) ? '#2a0f18' : '#1e293b');
        const activeLayerColor = selectedVlanId !== null ? getVlanById(selectedVlanId).color : '#3b82f6';
        rect.setAttribute('stroke', isSelected ? '#ffffff' : ((!devHasInternet && inFailover) ? '#ef4444' : (hasActiveVlan ? activeLayerColor : '#ef4444')));
        rect.setAttribute('stroke-width', isSelected ? '2.8' : '1.8');
        nodeG.appendChild(rect);
        clipSvgGroup(nodeG, 210, 86, 10);

        const roleColors = {{ gateway: '#8b5cf6', switch: '#3b82f6', ap: '#10b981' }};
        const badge = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        badge.setAttribute('x', '10');
        badge.setAttribute('y', '10');
        badge.setAttribute('width', '54');
        badge.setAttribute('height', '16');
        badge.setAttribute('rx', '4');
        badge.setAttribute('fill', roleColors[dev.role] || '#3b82f6');
        nodeG.appendChild(badge);

        const badgeTxt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        badgeTxt.setAttribute('x', '37');
        badgeTxt.setAttribute('y', '21');
        badgeTxt.setAttribute('text-anchor', 'middle');
        badgeTxt.setAttribute('fill', '#ffffff');
        badgeTxt.setAttribute('font-size', '9');
        badgeTxt.setAttribute('font-weight', '800');
        badgeTxt.textContent = dev.role.toUpperCase();
        nodeG.appendChild(badgeTxt);

        // Failover Internet Access Pill on Device
        const inetPill = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        inetPill.setAttribute('x', '68');
        inetPill.setAttribute('y', '10');
        inetPill.setAttribute('width', '62');
        inetPill.setAttribute('height', '16');
        inetPill.setAttribute('rx', '4');
        inetPill.setAttribute('fill', devHasInternet ? 'rgba(16,185,129,0.22)' : 'rgba(239,68,68,0.28)');
        inetPill.setAttribute('stroke', devHasInternet ? '#10b981' : '#ef4444');
        inetPill.setAttribute('stroke-width', '0.9');
        nodeG.appendChild(inetPill);

        const inetTxt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        inetTxt.setAttribute('x', '99');
        inetTxt.setAttribute('y', '20.5');
        inetTxt.setAttribute('text-anchor', 'middle');
        inetTxt.setAttribute('fill', devHasInternet ? '#6ee7b7' : '#fca5a5');
        inetTxt.setAttribute('font-size', '7.6');
        inetTxt.setAttribute('font-weight', '800');
        inetTxt.textContent = devHasInternet ? '🌐 INET ON' : '🚫 NO INET';
        nodeG.appendChild(inetTxt);

        const ipTxt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        ipTxt.setAttribute('x', '200');
        ipTxt.setAttribute('y', '21');
        ipTxt.setAttribute('text-anchor', 'end');
        ipTxt.setAttribute('fill', '#94a3b8');
        ipTxt.setAttribute('font-size', '10');
        ipTxt.textContent = dev.ip;
        nodeG.appendChild(ipTxt);

        const nameTxt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        nameTxt.setAttribute('x', '12');
        nameTxt.setAttribute('y', '42');
        nameTxt.setAttribute('fill', '#f8fafc');
        nameTxt.setAttribute('font-size', '13');
        nameTxt.setAttribute('font-weight', '700');
        nameTxt.textContent = dev.name.length > 24 ? dev.name.slice(0, 22) + '…' : dev.name;
        nodeG.appendChild(nameTxt);

        const stripY = 54;
        const maxPortsShown = Math.min(dev.ports.length, 12);
        dev.ports.slice(0, maxPortsShown).forEach((pt, idx) => {{
          const px = 12 + idx * 15.5;
          const pRect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          pRect.setAttribute('x', px);
          pRect.setAttribute('y', stripY);
          pRect.setAttribute('width', '13');
          pRect.setAttribute('height', '11');
          pRect.setAttribute('rx', '2');

          let pFill = '#334155';
          if (!pt.enabled) {{
            pFill = '#1e293b';
          }} else if (selectedVlanId !== null) {{
            if (pt.native_vlan === selectedVlanId) pFill = '#10b981';
            else if ((pt.tagged_vlans || []).includes(selectedVlanId)) pFill = '#3b82f6';
            else if ((pt.blocked_vlans || []).includes(selectedVlanId)) pFill = '#ef4444';
          }} else {{
            const nv = getVlanById(pt.native_vlan || 1);
            pFill = nv.color;
          }}
          pRect.setAttribute('fill', pFill);
          nodeG.appendChild(pRect);
        }});

        const summaryTxt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        summaryTxt.setAttribute('x', '12');
        summaryTxt.setAttribute('y', '78');
        summaryTxt.setAttribute('fill', blockedCount > 0 ? '#fca5a5' : '#94a3b8');
        summaryTxt.setAttribute('font-size', '10');
        if (selectedVlanId !== null) {{
          summaryTxt.textContent = `Layer ${{selectedVlanId}}: ${{nativeCount}} Native · ${{taggedCount}} Tagged · ${{blockedCount}} Blocked`;
        }} else {{
          summaryTxt.textContent = `${{dev.ports.length}} Ports · ${{dev.active_vlans.length}} VLANs · ${{blockedCount}} Restricted`;
        }}
        nodeG.appendChild(summaryTxt);

        nodesLayer.appendChild(nodeG);
      }});

      // 3. Draw Client, Hypervisor, VM & Kubernetes Nodes (Draggable only if in/utilizing active VLAN)
      if (showClients) {{
        TOPOLOGY.clients.forEach(cl => {{
          const pos = positions[cl.id];
          if (!pos) return;

          const nType = cl.node_type || 'endpoint';
          const isSpecial = nType !== 'endpoint';
          const boxW = isSpecial ? 164 : 146;
          const boxH = isSpecial ? 56 : 46;
          const ox = boxW / 2;
          const oy = boxH / 2;
          const clHasInternet = doesEntityGetInternetInFailover(cl, false, activeWanIsp);
          const fTier = (cl.failover_tier || 'standard').toUpperCase();
          const shortTier = fTier === 'CRITICAL' ? 'CRIT' : (fTier === 'RESTRICTED' ? 'LOCAL' : 'STD');

          // A Hypervisor host is active on a VLAN layer if its management VLAN matches OR if any VM/K8s node it hosts is on that VLAN
          const hostsVlanGuest = nType === 'hypervisor' && selectedVlanId !== null && TOPOLOGY.clients.some(
            guest => (guest.vm_host_mac || '').toLowerCase() === (cl.mac || '').toLowerCase() && guest.vlan_id === selectedVlanId
          );
          const belongsToLayer = selectedVlanId === null || cl.vlan_id === selectedVlanId || hostsVlanGuest;

          const clG = document.createElementNS('http://www.w3.org/2000/svg', 'g');
          clG.setAttribute('class', belongsToLayer ? 'draggable-node' : 'locked-node');
          clG.setAttribute('data-node-id', cl.id);
          clG.setAttribute('data-offset-x', String(ox));
          clG.setAttribute('data-offset-y', String(oy));
          clG.setAttribute('transform', `translate(${{pos.x - ox}}, ${{pos.y - oy}})`);
          clG.style.opacity = belongsToLayer ? '1' : '0.16';

          attachSvgNodeDrag(clG, cl.id, belongsToLayer, () => {{
            if (cl.parent_mac) {{
              selectedNodeId = cl.parent_mac;
              selectedPortIdx = cl.parent_port || null;
              renderInspector();
            }}
          }});

          const typeThemes = {{
            hypervisor: {{ fill: '#1e1b4b', stroke: '#a855f7', badge: 'HYPERVISOR', badgeColor: '#9333ea' }},
            vm: {{ fill: '#082f49', stroke: '#38bdf8', badge: 'VM GUEST', badgeColor: '#0284c7' }},
            k8s_control_plane: {{ fill: '#0f2942', stroke: '#60a5fa', badge: 'K8S CP', badgeColor: '#2563eb' }},
            k8s_worker: {{ fill: '#062c26', stroke: '#34d399', badge: 'K8S WORKER', badgeColor: '#059669' }}
          }};
          const theme = typeThemes[nType];

          const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          rect.setAttribute('width', String(boxW));
          rect.setAttribute('height', String(boxH));
          rect.setAttribute('rx', '8');
          rect.setAttribute('fill', (!clHasInternet && inFailover) ? '#2a0a12' : (theme ? theme.fill : '#0f172a'));
          rect.setAttribute('stroke', (!clHasInternet && inFailover) ? '#ef4444' : (theme ? theme.stroke : (cl.vlan_color || '#64748b')));
          rect.setAttribute('stroke-width', (!clHasInternet && inFailover) ? '2.0' : (isSpecial ? '1.8' : '1.5'));
          if (cl.planned) rect.setAttribute('stroke-dasharray', '4,3');
          clG.appendChild(rect);
          clipSvgGroup(clG, boxW, boxH, 8);

          if (theme) {{
            const bRect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
            bRect.setAttribute('x', '7');
            bRect.setAttribute('y', '5');
            bRect.setAttribute('width', String(theme.badge.length * 5.2 + 7));
            bRect.setAttribute('height', '12');
            bRect.setAttribute('rx', '3');
            bRect.setAttribute('fill', theme.badgeColor);
            clG.appendChild(bRect);

            const bTxt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
            bTxt.setAttribute('x', String(7 + (theme.badge.length * 5.2 + 7) / 2));
            bTxt.setAttribute('y', '13.5');
            bTxt.setAttribute('text-anchor', 'middle');
            bTxt.setAttribute('fill', '#ffffff');
            bTxt.setAttribute('font-size', '7.2');
            bTxt.setAttribute('font-weight', '800');
            bTxt.textContent = theme.badge;
            clG.appendChild(bTxt);
          }}

          // Internet Access Status Badge in top-right corner of Client / VM / K8s block
          const inetBadgeW = clHasInternet ? 52 : 58;
          const inetRect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          inetRect.setAttribute('x', String(boxW - inetBadgeW - 5));
          inetRect.setAttribute('y', '5');
          inetRect.setAttribute('width', String(inetBadgeW));
          inetRect.setAttribute('height', '12');
          inetRect.setAttribute('rx', '3');
          inetRect.setAttribute('fill', clHasInternet ? 'rgba(16,185,129,0.22)' : 'rgba(239,68,68,0.32)');
          inetRect.setAttribute('stroke', clHasInternet ? '#10b981' : '#ef4444');
          inetRect.setAttribute('stroke-width', '0.8');
          clG.appendChild(inetRect);

          const inetLbl = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          inetLbl.setAttribute('x', String(boxW - inetBadgeW / 2 - 5));
          inetLbl.setAttribute('y', '13.5');
          inetLbl.setAttribute('text-anchor', 'middle');
          inetLbl.setAttribute('fill', clHasInternet ? '#6ee7b7' : '#fecaca');
          inetLbl.setAttribute('font-size', '6.8');
          inetLbl.setAttribute('font-weight', '800');
          inetLbl.textContent = clHasInternet ? `🌐 ${{shortTier}}` : '🚫 NO INET';
          clG.appendChild(inetLbl);

          const title = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          title.setAttribute('x', '8');
          title.setAttribute('y', isSpecial ? '31' : '27');
          title.setAttribute('fill', '#f8fafc');
          title.setAttribute('font-size', '10.2');
          title.setAttribute('font-weight', '700');
          const cleanName = cl.name.replace(/^VM:\s*/i, '');
          title.textContent = cleanName.length > 19 ? cleanName.slice(0, 18) + '…' : cleanName;
          clG.appendChild(title);

          const sub = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          sub.setAttribute('x', '8');
          sub.setAttribute('y', isSpecial ? '45' : '40');
          sub.setAttribute('fill', (!clHasInternet && inFailover) ? '#fca5a5' : '#94a3b8');
          sub.setAttribute('font-size', '8.8');
          if (!clHasInternet && inFailover) {{
            sub.textContent = `V${{cl.vlan_id}} • ${{cl.ip}} • Cut Off`;
          }} else if (nType === 'k8s_control_plane' || nType === 'k8s_worker') {{
            sub.textContent = `V${{cl.vlan_id}} • ${{cl.ip}} • ${{cl.k8s_pod_cidr || 'K8s'}}`;
          }} else if (nType === 'hypervisor') {{
            sub.textContent = `V${{cl.vlan_id}} • ${{cl.ip}} • ${{cl.vswitch ? 'vmbr0' : 'vSwitch'}}`;
          }} else {{
            sub.textContent = `VLAN ${{cl.vlan_id}} • ${{cl.ip}}`;
          }}
          clG.appendChild(sub);

          nodesLayer.appendChild(clG);
        }});
      }}

      // Resolve any remaining overlaps among link detail pills and node boxes
      resolveLinkPillOverlaps(positions, pillDescriptors, showClients);
    }}

    function attachSvgNodeDrag(nodeElement, nodeId, canMove, onClickCallback) {{
      nodeElement.addEventListener('mousedown', (e) => {{
        if (e.button !== 0) return;
        e.stopPropagation();
        if (!canMove) {{
          if (onClickCallback) onClickCallback();
          return;
        }}
        const positions = getCurrentPositionsMap();
        const curr = positions[nodeId] || {{ x: 0, y: 0 }};
        activeDragNode = {{
          id: nodeId,
          el: nodeElement,
          startMouseX: e.clientX,
          startMouseY: e.clientY,
          origX: curr.x,
          origY: curr.y,
          hasMoved: false,
          onClick: onClickCallback
        }};
        nodeElement.classList.add('dragging');
      }});
    }}

    function updateConnectedLinksInDom(nodeId, newX, newY) {{
      const positions = getCurrentPositionsMap();
      const linkGroups = document.querySelectorAll('#links-layer > g, #link-pills-layer > g');
      linkGroups.forEach(lg => {{
        const src = lg.getAttribute('data-link-src');
        const dst = lg.getAttribute('data-link-dst');
        if (src !== nodeId && dst !== nodeId) return;

        const srcPos = positions[src];
        const dstPos = positions[dst];
        if (!srcPos || !dstPos) return;

        const dx = dstPos.x - srcPos.x;
        const dy = dstPos.y - srcPos.y;
        const len = Math.hypot(dx, dy) || 1;
        const nx = -dy / len;
        const ny = dx / len;

        lg.querySelectorAll('line.link-main, line.link-halo').forEach(line => {{
          line.setAttribute('x1', srcPos.x);
          line.setAttribute('y1', srcPos.y);
          line.setAttribute('x2', dstPos.x);
          line.setAttribute('y2', dstPos.y);
        }});

        lg.querySelectorAll('line.link-dedicated-iso').forEach(dLine => {{
          const offsetPx = parseFloat(dLine.getAttribute('data-perp-offset') || '4.5');
          dLine.setAttribute('x1', srcPos.x + nx * offsetPx);
          dLine.setAttribute('y1', srcPos.y + ny * offsetPx);
          dLine.setAttribute('x2', dstPos.x + nx * offsetPx);
          dLine.setAttribute('y2', dstPos.y + ny * offsetPx);
        }});

        lg.querySelectorAll('line.link-trunc-bar').forEach(stopBar => {{
          const tFrac = parseFloat(stopBar.getAttribute('data-t-frac') || '0.24');
          const barHalf = parseFloat(stopBar.getAttribute('data-bar-half') || '10');
          const tx = srcPos.x + dx * tFrac;
          const ty = srcPos.y + dy * tFrac;
          stopBar.setAttribute('x1', tx - nx * barHalf);
          stopBar.setAttribute('y1', ty - ny * barHalf);
          stopBar.setAttribute('x2', tx + nx * barHalf);
          stopBar.setAttribute('y2', ty + ny * barHalf);
        }});

        const truncBg = lg.querySelector('.link-trunc-bg');
        const truncTxt = lg.querySelector('.link-trunc-txt');
        if (truncBg && truncTxt) {{
          const tFrac = parseFloat(truncBg.getAttribute('data-t-frac') || '0.24');
          const tBoxW = parseFloat(truncBg.getAttribute('data-box-w') || '92');
          const tBoxH = parseFloat(truncBg.getAttribute('data-box-h') || '15');
          const tx = srcPos.x + dx * tFrac;
          const ty = srcPos.y + dy * tFrac;
          truncBg.setAttribute('x', tx - tBoxW / 2);
          truncBg.setAttribute('y', ty - tBoxH / 2);
          truncTxt.setAttribute('x', tx);
          truncTxt.setAttribute('y', ty + 3);
        }}

        const rect = lg.querySelector('.link-main-pill') || lg.querySelector('rect:not(.link-trunc-bg)');
        const typeBar = lg.querySelector('.pill-type-bar');
        const t1 = lg.querySelector('.pill-line-1');
        const t2 = lg.querySelector('.pill-line-2');
        if (rect && t1) {{
          const tFrac = parseFloat(rect.getAttribute('data-t-frac') || '0.5');
          const perpPx = parseFloat(rect.getAttribute('data-perp-px') || '0');
          const midX = srcPos.x + dx * tFrac + nx * perpPx;
          const midY = srcPos.y + dy * tFrac + ny * perpPx;
          const boxW = parseFloat(rect.getAttribute('data-box-w') || '110');
          const boxH = parseFloat(rect.getAttribute('data-box-h') || '20');
          rect.setAttribute('x', midX - boxW / 2);
          rect.setAttribute('y', midY - boxH / 2);
          if (typeBar) {{
            typeBar.setAttribute('x', midX - boxW / 2 + 1.5);
            typeBar.setAttribute('y', midY - boxH / 2 + 2);
          }}
          t1.setAttribute('x', midX + (typeBar ? 2 : 0));
          t1.setAttribute('y', t2 ? (midY - 3) : (midY + 3.5));
          if (t2) {{
            t2.setAttribute('x', midX + (typeBar ? 2 : 0));
            t2.setAttribute('y', midY + 9.5);
          }}
        }}
      }});
    }}

    function makeHtmlElementDraggable(el) {{
      let offsetX = 0;
      let offsetY = 0;
      el.addEventListener('mousedown', (e) => {{
        if (e.button !== 0) return;
        e.stopPropagation();
        const startX = e.clientX - offsetX;
        const startY = e.clientY - offsetY;
        el.style.zIndex = 30;

        const onMove = (me) => {{
          offsetX = me.clientX - startX;
          offsetY = me.clientY - startY;
          el.style.transform = `translate(${{offsetX}}px, ${{offsetY}}px)`;
        }};

        const onUp = () => {{
          el.style.zIndex = '';
          window.removeEventListener('mousemove', onMove);
          window.removeEventListener('mouseup', onUp);
        }};

        window.addEventListener('mousemove', onMove);
        window.addEventListener('mouseup', onUp);
      }});
    }}

    function renderStackedPlanes() {{
      const container = document.getElementById('planes-container');
      container.innerHTML = '';

      const vlansToShow = selectedVlanId !== null
        ? TOPOLOGY.vlans.filter(v => v.vlan_id === selectedVlanId)
        : TOPOLOGY.vlans;

      vlansToShow.forEach(vlan => {{
        const layer = TOPOLOGY.vlan_layers[vlan.vlan_id] || {{
          native_ports: [],
          tagged_ports: [],
          blocked_ports: []
        }};

        const plane = document.createElement('div');
        plane.className = 'vlan-plane';
        plane.style.setProperty('--plane-color', vlan.color);

        const nativeHtml = layer.native_ports.length
          ? layer.native_ports.map(p => `
              <span class="port-chip native" title="Drag block or hover: ${{p.port_name}} (${{p.profile_name}})">
                <strong>${{p.device_name}}</strong> P${{p.port_idx}}
              </span>`).join('')
          : '<span style="color:var(--text-muted); font-size:11px;">No untagged ports</span>';

        const taggedHtml = layer.tagged_ports.length
          ? layer.tagged_ports.map(p => `
              <span class="port-chip tagged" title="Drag block or hover: ${{p.port_name}} (${{p.profile_name}})">
                <strong>${{p.device_name}}</strong> P${{p.port_idx}}
              </span>`).join('')
          : '<span style="color:var(--text-muted); font-size:11px;">No tagged trunk ports</span>';

        const blockedHtml = layer.blocked_ports.length
          ? layer.blocked_ports.map(p => `
              <span class="port-chip blocked locked-node" title="Blocked (Not utilizing VLAN ${{vlan.vlan_id}}): ${{p.reason}}">
                &#x26D4; <strong>${{p.device_name}}</strong> P${{p.port_idx}} (${{p.port_name}})
              </span>`).join('')
          : '<span style="color:var(--text-muted); font-size:11px;">Allowed on all active ports</span>';

        plane.innerHTML = `
          <div class="plane-header">
            <div style="display:flex; align-items:center; gap:10px;">
              <span class="vlan-badge" style="--vlan-color:${{vlan.color}}; font-size:12px; padding:4px 10px;">
                LAYER VLAN ${{vlan.vlan_id}}
              </span>
              <h3 style="font-size:16px;">${{vlan.name}}</h3>
              <span style="color:var(--text-secondary); font-family:monospace; font-size:13px;">${{vlan.subnet}}</span>
            </div>
            <div style="font-size:12px; color:var(--text-secondary);">
              <strong>${{layer.client_count || 0}}</strong> Active Clients &bull; <span style="color:#93c5fd">Drag active blocks</span>
            </div>
          </div>
          <div class="plane-columns">
            <div class="plane-col">
              <h4 style="color:#34d399;">
                <span>Native / Untagged Ports (PVID)</span>
                <span>${{layer.native_ports.length}}</span>
              </h4>
              <div class="chip-list">${{nativeHtml}}</div>
            </div>
            <div class="plane-col">
              <h4 style="color:#60a5fa;">
                <span>Tagged 802.1Q Trunk Ports</span>
                <span>${{layer.tagged_ports.length}}</span>
              </h4>
              <div class="chip-list">${{taggedHtml}}</div>
            </div>
            <div class="plane-col">
              <h4 style="color:#f87171;">
                <span>Blocked / Pruned Ports (Locked)</span>
                <span>${{layer.blocked_ports.length}}</span>
              </h4>
              <div class="chip-list">${{blockedHtml}}</div>
            </div>
          </div>
        `;

        makeHtmlElementDraggable(plane);
        plane.querySelectorAll('.port-chip.native, .port-chip.tagged').forEach(chip => makeHtmlElementDraggable(chip));
        container.appendChild(plane);
      }});
    }}

    function renderPortMatrix() {{
      const container = document.getElementById('matrix-container');
      container.innerHTML = '';

      TOPOLOGY.devices.forEach(dev => {{
        const card = document.createElement('div');
        card.className = 'matrix-device-card';

        const vlanHeaders = TOPOLOGY.vlans.map(v => `
          <th style="text-align:center; border-bottom: 3px solid ${{v.color}};">
            VLAN ${{v.vlan_id}}<br/><span style="font-size:9px; font-weight:400;">${{v.name}}</span>
          </th>
        `).join('');

        const rows = dev.ports.map(pt => {{
          const cells = TOPOLOGY.vlans.map(v => {{
            if (!pt.enabled || pt.mode === 'disabled') {{
              return `<td style="text-align:center;"><span class="cell-badge cell-disabled">DISABLED</span></td>`;
            }}
            if (pt.mode === 'wan') {{
              return `<td style="text-align:center;"><span class="cell-badge cell-disabled">WAN</span></td>`;
            }}
            if (pt.native_vlan === v.vlan_id) {{
              return `<td style="text-align:center;"><span class="cell-badge cell-native">NATIVE</span></td>`;
            }}
            if ((pt.tagged_vlans || []).includes(v.vlan_id)) {{
              return `<td style="text-align:center;"><span class="cell-badge cell-tagged">TAGGED</span></td>`;
            }}
            const reason = (pt.block_reasons && pt.block_reasons[v.vlan_id]) || 'Blocked on port';
            return `<td style="text-align:center;" title="${{reason}}"><span class="cell-badge cell-blocked">&#x26D4; BLOCKED</span></td>`;
          }}).join('');

          const multiBadge = pt.multi_device_type === 'virtual_switch'
            ? `<span style="background:rgba(139,92,246,0.2); border:1px solid #a855f7; color:#d8b4fe; font-size:9.5px; padding:1px 5px; border-radius:4px; margin-left:4px;">&#x1F500; Virtual Switch (${{pt.multi_device_count || 2}} MACs)</span>`
            : (pt.multi_device_type === 'unmanaged_switch'
                ? `<span style="background:rgba(245,158,11,0.2); border:1px solid #f59e0b; color:#fcd34d; font-size:9.5px; padding:1px 5px; border-radius:4px; margin-left:4px;">&#x1F50C; Unmanaged Switch (${{pt.multi_device_count || 2}} MACs)</span>`
                : '');

          return `
            <tr>
              <td><strong>Port ${{pt.port_idx}}</strong></td>
              <td>${{pt.name}}${{multiBadge}}</td>
              <td><span style="color:var(--text-secondary)">${{pt.profile_name}}</span></td>
              <td>${{pt.up ? '<span style="color:#10b981">Up (' + (pt.speed_label || formatLinkSpeed(pt.speed)) + ')</span>' : '<span style="color:#64748b">Down</span>'}}</td>
              ${{cells}}
            </tr>
          `;
        }}).join('');

        card.innerHTML = `
          <div class="matrix-device-header">
            <div>
              <strong style="font-size:15px;">${{dev.name}}</strong>
              <span style="color:var(--text-secondary); font-size:12px; margin-left:10px;">${{dev.model}} &bull; ${{dev.ip}} &bull; ${{dev.mac}}</span>
            </div>
            <div style="font-size:12px; color:var(--text-secondary);">
              ${{dev.ports.length}} Interfaces
            </div>
          </div>
          <div style="overflow-x:auto;">
            <table class="port-matrix">
              <thead>
                <tr>
                  <th>Port</th>
                  <th>Description</th>
                  <th>Port Profile / Mode</th>
                  <th>Link State</th>
                  ${{vlanHeaders}}
                </tr>
              </thead>
              <tbody>
                ${{rows}}
              </tbody>
            </table>
          </div>
        `;
        container.appendChild(card);
      }});
    }}

    function renderInspector() {{
      const body = document.getElementById('inspector-body');
      const title = document.getElementById('inspector-title');
      const dev = TOPOLOGY.devices.find(d => d.mac === selectedNodeId) || TOPOLOGY.devices[0];
      if (!dev) {{
        body.innerHTML = '<p style="color:var(--text-secondary)">Select a device to inspect ports and blocked VLANs.</p>';
        return;
      }}

      title.textContent = `${{dev.name}} (${{dev.model}})`;

      const faceplateHtml = dev.ports.map(pt => {{
        let layerClass = '';
        if (!pt.enabled) {{
          layerClass = 'port-disabled';
        }} else if (selectedVlanId !== null) {{
          if (pt.native_vlan === selectedVlanId) layerClass = 'layer-native';
          else if ((pt.tagged_vlans || []).includes(selectedVlanId)) layerClass = 'layer-tagged';
          else if ((pt.blocked_vlans || []).includes(selectedVlanId)) layerClass = 'layer-blocked';
        }}

        const isSel = selectedPortIdx === pt.port_idx;
        const spdTxt = pt.up ? (pt.speed_label || formatLinkSpeed(pt.speed)) : 'Down';
        return `
          <div class="port-jack ${{pt.up ? 'port-up' : ''}} ${{layerClass}} ${{isSel ? 'selected' : ''}}"
               onclick="selectPort(${{pt.port_idx}})"
               title="Port ${{pt.port_idx}}: ${{pt.name}} (${{spdTxt}})">
            <span>P${{pt.port_idx}}</span>
            <span style="font-size:8px; font-weight:700; color:${{pt.up ? '#93c5fd' : '#64748b'}}">${{spdTxt}}</span>
            <span style="font-size:8px; font-weight:400; color:var(--text-secondary)">
              ${{pt.blocked_vlans.length > 0 ? '&#x26D4;' + pt.blocked_vlans.length : 'ALL'}}
            </span>
          </div>
        `;
      }}).join('');

      const portsToRender = selectedPortIdx !== null
        ? dev.ports.filter(p => p.port_idx === selectedPortIdx)
        : dev.ports;

      const devThirdParty = (TOPOLOGY.third_party_gear || []).filter(
        g => (g.uplink_device_mac || '').toLowerCase() === (dev.mac || '').toLowerCase()
      );
      const thirdPartyHtml = devThirdParty.length ? `
        <div class="inspector-section" style="background:rgba(245,158,11,0.1); border:1px solid rgba(245,158,11,0.45); border-radius:8px; padding:10px;">
          <h3 style="color:#fbbf24; margin-bottom:6px;">&#x1F50C; Detected 3rd-Party Networking Gear (${{devThirdParty.length}})</h3>
          ${{devThirdParty.map(g => `
            <div style="font-size:11.5px; margin-bottom:6px; color:var(--text-primary);">
              <strong>${{escapeHtml(g.name)}}</strong>
              <span style="color:#fcd34d; font-size:10px;">[${{escapeHtml(g.detection_method)}}]</span>
              <div style="font-size:10.5px; color:var(--text-secondary);">
                Port ${{g.uplink_port ?? '?'}} &bull; ${{escapeHtml(g.vendor || '')}}
                ${{g.ip ? ` &bull; ${{escapeHtml(g.ip)}}` : ''}}
              </div>
              <div style="font-size:10px; color:var(--text-muted);">${{escapeHtml(g.notes || '')}}</div>
            </div>
          `).join('')}}
        </div>
      ` : '';

      const portCardsHtml = portsToRender.map(pt => {{
        const nv = pt.native_vlan !== null ? getVlanById(pt.native_vlan) : null;
        const nativeBadge = nv
          ? `<span class="vlan-pill" style="background:${{nv.color}}33; color:#fff; border:1px solid ${{nv.color}}">VLAN ${{nv.vlan_id}}: ${{nv.name}}</span>`
          : `<span style="color:var(--text-muted)">None</span>`;

        const taggedBadges = (pt.tagged_vlans || []).length
          ? pt.tagged_vlans.map(vid => {{
              const tv = getVlanById(vid);
              return `<span class="vlan-pill" style="background:${{tv.color}}22; color:#cbd5e1; border:1px solid ${{tv.color}}88">VLAN ${{tv.vlan_id}} (${{tv.name}})</span>`;
            }}).join('')
          : `<span style="color:var(--text-muted)">None (Tagged VLANs Blocked)</span>`;

        const blockedBadges = (pt.blocked_vlans || []).length
          ? pt.blocked_vlans.map(vid => {{
              const bv = getVlanById(vid);
              return `<span class="vlan-pill blocked" title="${{(pt.block_reasons && pt.block_reasons[vid]) || ''}}">&#x26D4; VLAN ${{bv.vlan_id}} (${{bv.name}})</span>`;
            }}).join('')
          : `<span style="color:#10b981; font-weight:600;">No VLANs Blocked (Full Trunk)</span>`;

        let activeLayerBlockReason = '';
        if (selectedVlanId !== null && (pt.blocked_vlans || []).includes(selectedVlanId)) {{
          const reason = (pt.block_reasons && pt.block_reasons[selectedVlanId]) || 'Blocked by port configuration';
          activeLayerBlockReason = `
            <div class="block-reason-box">
              <strong>VLAN ${{selectedVlanId}} Blocked on Port ${{pt.port_idx}}:</strong><br/>
              ${{reason}}
            </div>
          `;
        }}

        const spd = pt.speed || 0;
        const tp = pt.throughput_mbps || 0;
        const utilPct = spd > 0 ? Math.min(100, Math.round((tp / spd) * 100)) : 0;
        const med = pt.media || shortMediumLabel('');

        const multiDevNote = pt.multi_device_type === 'virtual_switch'
          ? `<div style="font-size:10.5px; color:#d8b4fe; margin-top:3px;">&#x1F500; <strong>Virtual Switch (vSwitch)</strong> detected (${{pt.multi_device_count || 2}} MACs on this port)</div>`
          : (pt.multi_device_type === 'unmanaged_switch'
              ? `<div style="font-size:10.5px; color:#fcd34d; margin-top:3px;">&#x1F50C; <strong>Unmanaged Switch</strong> detected (${{pt.multi_device_count || 2}} MACs on this port)</div>`
              : '');

        return `
          <div class="port-detail-card">
            <div class="port-detail-header">
              <strong style="font-size:13px;">Port ${{pt.port_idx}}: ${{pt.name}}</strong>
              <span class="cell-badge ${{pt.up ? 'cell-native' : 'cell-disabled'}}">
                ${{pt.enabled ? (pt.up ? formatLinkSpeed(spd) + ' • ' + shortMediumLabel(med) : 'Link Down') : 'Disabled'}}
              </span>
            </div>
            ${{multiDevNote}}
            <div style="font-size:11px; color:var(--text-secondary);">
              Medium: <strong style="color:#93c5fd">${{med}}</strong> &bull;
              Throughput: <strong style="color:${{utilPct >= 80 ? '#f87171' : (utilPct >= 65 ? '#fbbf24' : '#34d399')}}">${{tp}} Mbps (${{utilPct}}%)</strong>
              ${{pt.poe_power ? ` &bull; PoE: ${{pt.poe_power}}W` : ''}}
            </div>
            <div style="font-size:11px; color:var(--text-secondary);">
              Profile: <strong style="color:var(--text-primary)">${{pt.profile_name}}</strong>
            </div>
            ${{activeLayerBlockReason}}
            <div class="vlan-tag-group">
              <div>
                <div style="color:#34d399; font-weight:700; margin-bottom:2px;">Native / Untagged VLAN:</div>
                ${{nativeBadge}}
              </div>
              <div>
                <div style="color:#60a5fa; font-weight:700; margin-bottom:2px;">Allowed Tagged VLANs (${{pt.tagged_vlans.length}}):</div>
                ${{taggedBadges}}
              </div>
              <div>
                <div style="color:#f87171; font-weight:700; margin-bottom:2px;">Blocked VLANs on Port (${{pt.blocked_vlans.length}}):</div>
                ${{blockedBadges}}
              </div>
            </div>
          </div>
        `;
      }}).join('');

      const devLinks = TOPOLOGY.links.filter(l => l.source === dev.mac || l.target === dev.mac);
      const linkCardsHtml = devLinks.map(l => {{
        const peerName = l.source === dev.mac ? l.target_name : l.source_name;
        const util = Math.min(100, Math.round(l.utilization_pct || 0));
        const barColor = l.is_bottleneck ? (l.bottleneck_severity === 'critical' ? '#ef4444' : '#f59e0b') : '#10b981';
        const isoCarried = l.isolated_vlans_carried || [];
        const truncList = l.truncated_vlans || [];
        const isoTruncBadges = `
          <div style="display:flex; flex-wrap:wrap; gap:4px; margin-top:4px; font-size:10px;">
            ${{l.is_dedicated_isolated_line && l.dedicated_isolated_vlan
              ? `<span style="background:rgba(245,158,11,0.18); border:1px solid #f59e0b; color:#fcd34d; padding:1px 6px; border-radius:4px; font-weight:700;">&#x1F512; Dedicated Isolated Line (V${{l.dedicated_isolated_vlan}})</span>`
              : (isoCarried.length
                  ? `<span style="background:rgba(245,158,11,0.14); border:1px solid rgba(245,158,11,0.5); color:#fcd34d; padding:1px 6px; border-radius:4px;">&#x1F512; Parallel Iso: V${{isoCarried.join(', V')}}</span>`
                  : '')}}
            ${{truncList.length
              ? `<span style="background:rgba(244,63,94,0.18); border:1px solid #fb7185; color:#fda4af; padding:1px 6px; border-radius:4px; font-weight:700;">&#x2702; Truncated: V${{truncList.join(', V')}}</span>`
              : ''}}
          </div>
        `;
        return `
          <div style="background:rgba(15,23,42,0.75); border:1px solid ${{l.is_bottleneck ? barColor : 'var(--border)'}}; border-radius:7px; padding:8px 10px; margin-bottom:7px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
              <strong style="font-size:12px;">&rarr; ${{peerName}}</strong>
              <span style="font-size:10.5px; font-weight:800; color:#93c5fd;">${{formatLinkSpeed(l.speed)}} &bull; ${{shortMediumLabel(l.medium)}}</span>
            </div>
            <div style="font-size:10.5px; color:var(--text-secondary); margin-top:2px;">
              Medium: ${{l.medium || 'Cat6 RJ45'}} &bull; Throughput: <strong>${{Math.round(l.throughput_mbps || 0)}} Mbps (${{util}}%)</strong>
              ${{l.oversubscription_ratio && l.oversubscription_ratio > 1.1 ? ` &bull; Oversub: <strong style="color:#fbbf24">${{l.oversubscription_ratio}}:1</strong>` : ''}}
            </div>
            ${{isoTruncBadges}}
            <div style="height:5px; background:#1e293b; border-radius:3px; overflow:hidden; margin:5px 0;">
              <div style="width:${{Math.max(4, util)}}%; height:100%; background:${{barColor}};"></div>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
              <span style="font-size:10px; color:${{l.is_bottleneck ? (l.bottleneck_severity === 'critical' ? '#fca5a5' : '#fde68a') : '#6ee7b7'}};">
                ${{l.is_bottleneck ? '&#x26A0; ' + l.bottleneck_reason : '&#x2714; ' + (l.bottleneck_reason || 'Optimal link capacity')}}
              </span>
              ${{l.is_bottleneck ? `<button class="btn-mini" style="border-color:#34d399; color:#34d399; white-space:nowrap;" onclick="autoUpgradeBottleneckedLink('${{l.id}}')">&#x26A1; Upgrade to 10G SFP+</button>` : ''}}
            </div>
          </div>
        `;
      }}).join('');

      const wan = ensureWanConfig();
      const activeIsp = getActiveWanIsp();
      const devHasInet = doesEntityGetInternetInFailover(dev, true, activeIsp);
      const connectedClients = TOPOLOGY.clients.filter(c => (c.parent_mac || '').toLowerCase() === dev.mac);
      const wanInspectorHtml = `
        <div class="inspector-section" style="background:rgba(15,23,42,0.65); border:1px solid var(--border); border-radius:8px; padding:10px;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
            <h3 style="margin:0;">🌐 Multi-WAN &amp; Failover Policy (${{wan.isps.length}}/${{wan.max_supported_isps}} Max ISPs)</h3>
            <span class="cell-badge ${{devHasInet ? 'cell-native' : 'cell-blocked'}}">${{devHasInet ? '🌐 INET ALLOWED' : '🚫 CUT OFF IN FAILOVER'}}</span>
          </div>
          <div style="font-size:11px; color:var(--text-secondary); margin-bottom:8px;">
            Active WAN: <strong style="color:#34d399">${{activeIsp ? activeIsp.wan_id + ' — ' + activeIsp.name : 'None'}}</strong>
            &bull; Device Failover Tier:
            <select style="background:#0f172a; color:#f8fafc; border:1px solid var(--border); border-radius:4px; padding:2px 5px; font-size:10.5px; margin-left:4px;"
                    onchange="updateEntityFailoverTier('${{dev.mac}}', true, this.value)">
              <option value="critical" ${{(dev.failover_tier || 'critical') === 'critical' ? 'selected' : ''}}>Critical (Always Allowed in All Failovers)</option>
              <option value="standard" ${{dev.failover_tier === 'standard' ? 'selected' : ''}}>Standard (Secondary Broadband WAN2 Only)</option>
              <option value="restricted" ${{dev.failover_tier === 'restricted' ? 'selected' : ''}}>Restricted (Blocked in Any Failover)</option>
            </select>
          </div>
          ${{connectedClients.length > 0 ? `
            <div style="font-size:10.5px; color:var(--text-secondary); border-top:1px solid var(--border); padding-top:6px;">
              <strong>Connected Endpoints / VMs Internet Access in Current State (${{activeIsp ? activeIsp.wan_id : 'WAN1'}}):</strong>
              <div style="display:flex; flex-direction:column; gap:4px; margin-top:4px;">
                ${{connectedClients.map(c => {{
                  const ok = doesEntityGetInternetInFailover(c, false, activeIsp);
                  return `
                    <div style="display:flex; justify-content:space-between; align-items:center; background:rgba(30,41,59,0.55); padding:3px 6px; border-radius:4px;">
                      <span><strong>${{c.name}}</strong> <span style="color:#94a3b8">(V${{c.vlan_id}})</span></span>
                      <div style="display:flex; align-items:center; gap:5px;">
                        <select style="background:#0f172a; color:#cbd5e1; border:1px solid var(--border); border-radius:3px; font-size:9.5px; padding:1px 3px;"
                                onchange="updateEntityFailoverTier('${{c.id}}', false, this.value)">
                          <option value="critical" ${{c.failover_tier === 'critical' ? 'selected' : ''}}>Critical</option>
                          <option value="standard" ${{(!c.failover_tier || c.failover_tier === 'standard') ? 'selected' : ''}}>Standard</option>
                          <option value="restricted" ${{c.failover_tier === 'restricted' ? 'selected' : ''}}>Restricted</option>
                        </select>
                        <span style="font-weight:800; color:${{ok ? '#34d399' : '#f87171'}};">${{ok ? '🌐 ON' : '🚫 OFF'}}</span>
                      </div>
                    </div>
                  `;
                }}).join('')}}
              </div>
            </div>
          ` : ''}}
        </div>
      `;

      const hwLim = dev.hardware_limits || {{}};
      const hwMaxSpd = getDeviceMaxSpeedMbps(dev);
      const hwLimitsHtml = `
        <div class="inspector-section" style="background:rgba(59,130,246,0.08); border:1px solid rgba(59,130,246,0.35); border-radius:8px; padding:10px;">
          <h3 style="color:#93c5fd; margin-bottom:6px;">Hardware Limits &amp; Port Restrictions</h3>
          <div style="font-size:11.5px; color:var(--text-secondary); line-height:1.55;">
            <div><strong>Max Port Speed:</strong> ${{formatLinkSpeed(hwMaxSpd)}} &bull; <strong>Ports:</strong> ${{hwLim.ports || dev.ports.length}}</div>
            <div><strong>PoE Output:</strong> ${{hwLim.poe ? `Yes (${{hwLim.poe_budget_w || '?'}}W)` : 'No'}} &bull; <strong>SFP+:</strong> ${{hwLim.sfp_plus ? 'Yes' : 'No'}}</div>
            ${{hwLim.ids_ips_mbps ? `<div><strong>IDS/IPS Max Throughput:</strong> ${{formatLinkSpeed(hwLim.ids_ips_mbps)}}</div>` : ''}}
          </div>
        </div>
      `;

      body.innerHTML = `
        ${{wanInspectorHtml}}
        ${{hwLimitsHtml}}
        ${{thirdPartyHtml}}
        <div class="inspector-section">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
            <h3>Interactive Port Faceplate (Click Port to Filter)</h3>
            ${{selectedPortIdx !== null ? '<button class="btn-mini" onclick="selectPort(null)">Show All Ports</button>' : ''}}
          </div>
          <div class="switch-faceplate">${{faceplateHtml}}</div>
        </div>
        <div class="inspector-section">
          <h3>Connected Links: Speed, Medium &amp; Bottlenecks (${{devLinks.length}})</h3>
          ${{linkCardsHtml || '<p style="font-size:11px; color:var(--text-secondary);">No active links on this device.</p>'}}
        </div>
        <div class="inspector-section">
          <h3>Per-Port VLAN Permissions &amp; Blocked VLANs</h3>
          ${{portCardsHtml}}
        </div>
      `;
    }}

    function selectPort(portIdx) {{
      if (selectedPortIdx === portIdx) {{
        selectedPortIdx = null;
      }} else {{
        selectedPortIdx = portIdx;
      }}
      renderInspector();
    }}

    function setupCanvasInteractions() {{
      const svg = document.getElementById('topology-svg');

      svg.addEventListener('mousedown', (e) => {{
        if (e.button !== 0 || activeDragNode) return;
        isPanning = true;
        svg.classList.add('panning');
        panStart = {{ x: e.clientX - transform.x, y: e.clientY - transform.y }};
      }});

      window.addEventListener('mousemove', (e) => {{
        if (activeDragNode) {{
          const dx = (e.clientX - activeDragNode.startMouseX) / transform.k;
          const dy = (e.clientY - activeDragNode.startMouseY) / transform.k;
          if (Math.abs(dx) > 2 || Math.abs(dy) > 2) {{
            activeDragNode.hasMoved = true;
          }}
          const newX = activeDragNode.origX + dx;
          const newY = activeDragNode.origY + dy;

          const positions = getCurrentPositionsMap();
          positions[activeDragNode.id] = {{ x: newX, y: newY }};

          const ox = parseFloat(activeDragNode.el.getAttribute('data-offset-x') || '105');
          const oy = parseFloat(activeDragNode.el.getAttribute('data-offset-y') || '42');
          activeDragNode.el.setAttribute('transform', `translate(${{newX - ox}}, ${{newY - oy}})`);
          updateConnectedLinksInDom(activeDragNode.id, newX, newY);
          return;
        }}

        if (!isPanning) return;
        transform.x = e.clientX - panStart.x;
        transform.y = e.clientY - panStart.y;
        const g = document.getElementById('viewport-group');
        g.setAttribute('transform', `translate(${{transform.x}}, ${{transform.y}}) scale(${{transform.k}})`);
      }});

      window.addEventListener('mouseup', () => {{
        if (activeDragNode) {{
          activeDragNode.el.classList.remove('dragging');
          if (!activeDragNode.hasMoved && activeDragNode.onClick) {{
            activeDragNode.onClick();
          }} else if (activeDragNode.hasMoved) {{
            const positions = getCurrentPositionsMap();
            resolveCollisionsInMap(positions, activeDragNode.id);
            savePositions();
            renderTopologySvg();
          }}
          activeDragNode = null;
        }}
        if (isPanning) {{
          isPanning = false;
          svg.classList.remove('panning');
        }}
      }});

      svg.addEventListener('wheel', (e) => {{
        e.preventDefault();
        const factor = e.deltaY < 0 ? 1.1 : 0.9;
        zoomCanvas(factor);
      }}, {{ passive: false }});
    }}

    function zoomCanvas(factor) {{
      transform.k = Math.min(2.5, Math.max(0.35, transform.k * factor));
      const g = document.getElementById('viewport-group');
      g.setAttribute('transform', `translate(${{transform.x}}, ${{transform.y}}) scale(${{transform.k}})`);
    }}

    function resetCamera() {{
      const svg = document.getElementById('topology-svg');
      const vp = document.getElementById('viewport-group');
      if (svg && vp) {{
        try {{
          const bbox = vp.getBBox();
          const vw = svg.clientWidth || svg.getBoundingClientRect().width;
          const vh = svg.clientHeight || svg.getBoundingClientRect().height;
          if (bbox.width > 0 && bbox.height > 0 && vw > 0 && vh > 0) {{
            const pad = 48;
            const availW = Math.max(100, vw - pad * 2);
            const availH = Math.max(100, vh - pad * 2);
            const k = Math.max(0.2, Math.min(1.25, Math.min(availW / bbox.width, availH / bbox.height)));
            const cx = bbox.x + bbox.width / 2;
            const cy = bbox.y + bbox.height / 2;
            transform = {{
              x: (vw / 2) - (cx * k),
              y: (vh / 2) - (cy * k),
              k: k,
            }};
            vp.setAttribute('transform', `translate(${{transform.x}}, ${{transform.y}}) scale(${{transform.k}})`);
            return;
          }}
        }} catch (e) {{}}
      }}
      transform = {{ x: 60, y: 40, k: 0.95 }};
      renderTopologySvg();
    }}

    /* Auth Modal Logic (Login & API Key) */
    function openAuthModal(type) {{
      closeAuthModals();
      if (type === 'login') {{
        document.getElementById('modal-login').classList.add('open');
        updateLoginCliPreview();
      }} else {{
        document.getElementById('modal-apikey').classList.add('open');
        updateApiKeyCliPreview();
      }}
    }}

    function closeAuthModals() {{
      document.getElementById('modal-login').classList.remove('open');
      document.getElementById('modal-apikey').classList.remove('open');
      const provModal = document.getElementById('modal-provision');
      if (provModal) provModal.classList.remove('open');
      const ispModal = document.getElementById('modal-edit-isp');
      if (ispModal) ispModal.classList.remove('open');
    }}

    function openIspEditModal(ispId) {{
      const wan = ensureWanConfig();
      const isp = (wan.isps || []).find(i => i.id === ispId);
      if (!isp) return;
      closeAuthModals();
      document.getElementById('edit-isp-id').value = isp.id;
      document.getElementById('edit-isp-name').value = isp.name || '';
      document.getElementById('edit-isp-wanslot').value = isp.wan_slot || isp.wan_id || 'WAN1';
      document.getElementById('edit-isp-provider').value = isp.provider || '';
      document.getElementById('edit-isp-port').value = isp.gateway_port || 9;
      document.getElementById('edit-isp-ip').value = isp.public_ip || '';
      document.getElementById('edit-isp-down').value = isp.speed_down_mbps || 1000;
      document.getElementById('edit-isp-up').value = isp.speed_up_mbps || 1000;
      document.getElementById('edit-isp-latency').value = isp.latency_ms ?? 10;
      document.getElementById('edit-isp-medium').value = isp.medium || '';
      document.getElementById('edit-isp-sla-lat').value = isp.sla_latency_threshold_ms || 95;
      document.getElementById('edit-isp-sla-loss').value = isp.sla_packet_loss_pct ?? 5;
      document.getElementById('edit-isp-policy').value = isp.failover_policy || isp.policy_mode || '';
      document.getElementById('edit-isp-metered').checked = !!isp.metered;
      document.getElementById('modal-edit-isp').classList.add('open');
    }}

    function saveIspEditModal() {{
      const wan = ensureWanConfig();
      const ispId = document.getElementById('edit-isp-id').value;
      const isp = (wan.isps || []).find(i => i.id === ispId);
      if (!isp) return;
      const slot = document.getElementById('edit-isp-wanslot').value.trim() || isp.wan_id || 'WAN1';
      isp.name = document.getElementById('edit-isp-name').value.trim() || isp.name;
      isp.wan_id = slot;
      isp.wan_slot = slot;
      isp.provider = document.getElementById('edit-isp-provider').value.trim();
      isp.gateway_port = parseInt(document.getElementById('edit-isp-port').value, 10) || isp.gateway_port;
      isp.public_ip = document.getElementById('edit-isp-ip').value.trim();
      isp.speed_down_mbps = parseInt(document.getElementById('edit-isp-down').value, 10) || 0;
      isp.speed_up_mbps = parseInt(document.getElementById('edit-isp-up').value, 10) || 0;
      isp.latency_ms = parseInt(document.getElementById('edit-isp-latency').value, 10) || 0;
      isp.medium = document.getElementById('edit-isp-medium').value.trim();
      isp.sla_latency_threshold_ms = parseInt(document.getElementById('edit-isp-sla-lat').value, 10) || 95;
      isp.sla_packet_loss_pct = parseFloat(document.getElementById('edit-isp-sla-loss').value) || 5;
      const pol = document.getElementById('edit-isp-policy').value.trim();
      isp.failover_policy = pol;
      isp.policy_mode = pol;
      isp.metered = document.getElementById('edit-isp-metered').checked;
      closeAuthModals();
      renderAll();
    }}

    /* Provision / Clone Stack & Preconfigure VLANs Modal */
    let currentProvisionTab = 'template';

    function openProvisionModal() {{
      closeAuthModals();
      document.getElementById('modal-provision').classList.add('open');
      const ta = document.getElementById('prov-template-json');
      if (!ta.value.trim()) {{
        loadCurrentTemplate();
      }}
    }}

    function switchProvisionTab(tab) {{
      currentProvisionTab = tab;
      document.getElementById('prov-tab-template').classList.toggle('active', tab === 'template');
      document.getElementById('prov-tab-clone').classList.toggle('active', tab === 'clone');
      document.getElementById('prov-pane-template').style.display = tab === 'template' ? 'block' : 'none';
      document.getElementById('prov-pane-clone').style.display = tab === 'clone' ? 'block' : 'none';
    }}

    function toggleProvisionAuthFields() {{
      const authType = document.getElementById('prov-auth-type').value;
      document.getElementById('prov-user-wrap').style.display = authType === 'login' ? 'block' : 'none';
      document.getElementById('prov-pass-wrap').style.display = authType === 'login' ? 'block' : 'none';
      document.getElementById('prov-apikey-wrap').style.display = authType === 'apikey' ? 'block' : 'none';
    }}

    async function loadCurrentTemplate() {{
      const statusEl = document.getElementById('prov-status');
      try {{
        const res = await apiFetch('/api/template');
        if (!res.ok) throw new Error('Run with --serve to load live/current template from backend.');
        const data = await res.json();
        document.getElementById('prov-template-json').value = JSON.stringify(data, null, 2);
        statusEl.className = 'status-msg success';
        statusEl.textContent = `Loaded ${{data.vlans ? data.vlans.length : 0}} VLAN(s) and ${{data.port_profiles ? data.port_profiles.length : 0}} port profile(s).`;
      }} catch (err) {{
        statusEl.className = 'status-msg error';
        statusEl.textContent = err.message || 'Requires --serve mode.';
      }}
    }}

    async function loadStarterTemplate() {{
      const statusEl = document.getElementById('prov-status');
      try {{
        const res = await apiFetch('/api/starter-template');
        if (!res.ok) throw new Error('Run with --serve to load starter template.');
        const data = await res.json();
        document.getElementById('prov-template-json').value = JSON.stringify(data, null, 2);
        statusEl.className = 'status-msg success';
        statusEl.textContent = 'Loaded starter VLAN & port-profile template.';
      }} catch (err) {{
        statusEl.className = 'status-msg error';
        statusEl.textContent = err.message || 'Requires --serve mode.';
      }}
    }}

    function downloadTemplateJson() {{
      const txt = document.getElementById('prov-template-json').value.trim();
      if (!txt) return;
      const blob = new Blob([txt], {{ type: 'application/json' }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'unifi_vlans_port_profiles.json';
      a.click();
      URL.revokeObjectURL(url);
    }}

    async function checkStackCompatibility() {{
      const statusEl = document.getElementById('prov-status');
      const reportEl = document.getElementById('prov-report');
      const payload = {{
        target_host: document.getElementById('prov-target-host').value.trim(),
        target_site: document.getElementById('prov-target-site').value.trim() || 'default',
        auth_type: document.getElementById('prov-auth-type').value,
        username: document.getElementById('prov-target-user').value.trim(),
        password: document.getElementById('prov-target-pass').value,
        api_key: document.getElementById('prov-target-apikey').value.trim(),
      }};
      if (currentProvisionTab === 'template') {{
        try {{
          payload.template = JSON.parse(document.getElementById('prov-template-json').value);
        }} catch (e) {{
          statusEl.className = 'status-msg error';
          statusEl.textContent = 'Invalid Template JSON: ' + e.message;
          return;
        }}
      }} else {{
        const dmTxt = document.getElementById('prov-device-map').value.trim();
        if (dmTxt) {{
          try {{ payload.device_map = JSON.parse(dmTxt); }} catch (e) {{
            statusEl.className = 'status-msg error';
            statusEl.textContent = 'Invalid Device Map JSON: ' + e.message;
            return;
          }}
        }}
      }}

      statusEl.className = 'status-msg';
      statusEl.textContent = 'Running hardware & controller compatibility check...';
      reportEl.style.display = 'none';
      try {{
        const res = await apiFetch('/api/check-compatibility', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(payload),
        }});
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Compatibility check failed');
        const lines = [`[COMPATIBILITY: ${{(data.status || 'unknown').toUpperCase()}}]`];
        (data.checks || []).forEach(c => lines.push(`  [${{c.status.toUpperCase()}}] ${{c.name}}: ${{c.detail}}`));
        if ((data.device_comparisons || []).length) {{
          lines.push('Matched Hardware:');
          data.device_comparisons.forEach(dc => {{
            lines.push(`  * ${{dc.source_name}} (${{dc.source_model}}, ${{dc.source_ports}}p) -> ${{dc.target_name}} (${{dc.target_model}}, ${{dc.target_ports}}p) [${{dc.status.toUpperCase()}}]`);
            (dc.notes || []).forEach(n => lines.push(`      ! ${{n}}`));
          }});
        }}
        if ((data.blocking_issues || []).length) {{
          lines.push('Blocking Issues:');
          data.blocking_issues.forEach(b => lines.push(`  x ${{b}}`));
        }}
        reportEl.textContent = lines.join('\\n');
        reportEl.style.display = 'block';
        statusEl.className = data.compatible ? ((data.warnings || []).length ? 'status-msg' : 'status-msg success') : 'status-msg error';
        statusEl.textContent = data.compatible
          ? ((data.warnings || []).length ? 'Compatible with warnings (review below).' : 'Hardware & controller are compatible!')
          : 'Incompatible configuration detected.';
      }} catch (err) {{
        statusEl.className = 'status-msg error';
        statusEl.textContent = err.message || 'Compatibility check failed. Ensure you started with --serve.';
      }}
    }}

    async function submitProvision(dryRun) {{
      const statusEl = document.getElementById('prov-status');
      const reportEl = document.getElementById('prov-report');
      const targetHost = document.getElementById('prov-target-host').value.trim();
      const targetSite = document.getElementById('prov-target-site').value.trim() || 'default';
      const authType = document.getElementById('prov-auth-type').value;

      if (!dryRun && !targetHost) {{
        statusEl.className = 'status-msg error';
        statusEl.textContent = 'Target UniFi OS Console URL is required for live provisioning.';
        return;
      }}
      if (!dryRun && !confirm(`Apply changes LIVE to ${{targetHost}} (site: ${{targetSite}})?`)) {{
        return;
      }}

      const payload = {{
        target_host: targetHost,
        target_site: targetSite,
        auth_type: authType,
        username: document.getElementById('prov-target-user').value.trim(),
        password: document.getElementById('prov-target-pass').value,
        api_key: document.getElementById('prov-target-apikey').value.trim(),
        dry_run: dryRun,
      }};

      if (currentProvisionTab === 'template') {{
        try {{
          payload.template = JSON.parse(document.getElementById('prov-template-json').value);
        }} catch (e) {{
          statusEl.className = 'status-msg error';
          statusEl.textContent = 'Invalid Template JSON: ' + e.message;
          return;
        }}
      }} else {{
        payload.sections = Array.from(document.querySelectorAll('.prov-sec:checked')).map(el => el.value);
        const dmTxt = document.getElementById('prov-device-map').value.trim();
        if (dmTxt) {{
          try {{
            payload.device_map = JSON.parse(dmTxt);
          }} catch (e) {{
            statusEl.className = 'status-msg error';
            statusEl.textContent = 'Invalid Device Map JSON: ' + e.message;
            return;
          }}
        }}
      }}

      statusEl.className = 'status-msg';
      statusEl.textContent = dryRun ? 'Running dry-run preview...' : 'Applying configuration to target controller...';
      reportEl.style.display = 'none';

      try {{
        const res = await apiFetch('/api/sync', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(payload),
        }});
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Sync failed');

        const lines = [];
        lines.push(`[${{data.dry_run ? 'DRY-RUN PREVIEW' : 'LIVE PROVISIONING'}}] Target: ${{data.target_site}} @ ${{data.target_host}}`);
        for (const [sec, st] of Object.entries(data.sections || {{}})) {{
          lines.push(`  - ${{sec}}: Created=${{st.created.length}}, Updated=${{st.updated.length}}, Skipped=${{st.skipped.length}}`);
        }}
        if ((data.device_matches || []).length) {{
          lines.push('Device Matches:');
          data.device_matches.forEach(m => lines.push(`  * ${{m.source}} -> ${{m.target}} (${{m.method}}, ${{m.ports}} ports)`));
        }}
        if ((data.warnings || []).length) {{
          lines.push('Warnings:');
          data.warnings.forEach(w => lines.push(`  ! ${{w}}`));
        }}
        if ((data.errors || []).length) {{
          lines.push('Errors:');
          data.errors.forEach(e => lines.push(`  x ${{e}}`));
        }}

        reportEl.textContent = lines.join('\\n');
        reportEl.style.display = 'block';
        statusEl.className = (data.errors && data.errors.length) ? 'status-msg error' : 'status-msg success';
        statusEl.textContent = dryRun ? 'Dry-run preview complete.' : 'Provisioning complete!';
      }} catch (err) {{
        statusEl.className = 'status-msg error';
        statusEl.textContent = err.message || 'Provisioning request failed. Ensure you started with --serve.';
      }}
    }}

    function updateLoginCliPreview() {{
      const host = document.getElementById('login-host').value.trim() || 'https://192.168.1.1';
      const site = document.getElementById('login-site').value.trim() || 'default';
      const user = document.getElementById('login-user').value.trim() || 'admin';
      const pass = document.getElementById('login-pass').value ? '***' : 'YOUR_PASSWORD';
      document.getElementById('login-cli-preview').textContent =
        `python3 unifi_mapper.py --host ${{host}} --site ${{site}} --username '${{user}}' --password '${{pass}}' --open`;
    }}

    function updateApiKeyCliPreview() {{
      const host = document.getElementById('apikey-host').value.trim() || 'https://192.168.1.1';
      const site = document.getElementById('apikey-site').value.trim() || 'default';
      const key = document.getElementById('apikey-val').value ? (document.getElementById('apikey-val').value.slice(0, 6) + '…') : 'YOUR_API_KEY';
      document.getElementById('apikey-cli-preview').textContent =
        `python3 unifi_mapper.py --host ${{host}} --site ${{site}} --api-key '${{key}}' --open`;
    }}

    function copyText(elId) {{
      const txt = document.getElementById(elId).textContent.trim();
      navigator.clipboard.writeText(txt);
    }}

    async function submitLoginConnect() {{
      const host = document.getElementById('login-host').value.trim();
      const site = document.getElementById('login-site').value.trim() || 'default';
      const username = document.getElementById('login-user').value.trim();
      const password = document.getElementById('login-pass').value;
      const statusEl = document.getElementById('login-status');

      if (!host || !username || !password) {{
        statusEl.className = 'status-msg error';
        statusEl.textContent = 'Please enter the UniFi OS Console URL, username, and password.';
        return;
      }}

      await connectToBackendOrController({{
        auth_type: 'login',
        host,
        site,
        username,
        password
      }}, statusEl);
    }}

    async function submitApiKeyConnect() {{
      const host = document.getElementById('apikey-host').value.trim();
      const site = document.getElementById('apikey-site').value.trim() || 'default';
      const api_key = document.getElementById('apikey-val').value.trim();
      const statusEl = document.getElementById('apikey-status');

      if (!host || !api_key) {{
        statusEl.className = 'status-msg error';
        statusEl.textContent = 'Please enter both the UniFi OS Console URL and your API Key.';
        return;
      }}

      await connectToBackendOrController({{
        auth_type: 'apikey',
        host,
        site,
        api_key
      }}, statusEl);
    }}

    async function connectToBackendOrController(payload, statusEl) {{
      statusEl.className = 'status-msg info';
      statusEl.textContent = 'Connecting to UniFi OS Console and mapping VLAN layers...';

      // 1. Try local Python UI server endpoint (/api/connect) if running via `unifi_mapper.py --serve`
      try {{
        const resp = await apiFetch('/api/connect', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(payload)
        }});
        if (resp.ok) {{
          const newTopology = await resp.json();
          if (newTopology && newTopology.vlans) {{
            TOPOLOGY = newTopology;
            selectedVlanId = null;
            selectedNodeId = TOPOLOGY.devices[0] ? TOPOLOGY.devices[0].mac : null;
            selectedPortIdx = null;
            updateTopCounters();
            computeDefaultHierarchicalLayout();
            renderAll();
            statusEl.className = 'status-msg success';
            statusEl.textContent = `Connected! Loaded ${{TOPOLOGY.vlans.length}} VLAN layers and ${{TOPOLOGY.devices.length}} devices.`;
            setTimeout(closeAuthModals, 900);
            return;
          }}
        }} else {{
          const errData = await resp.json().catch(() => ({{}}));
          if (errData.error) {{
            statusEl.className = 'status-msg error';
            statusEl.textContent = errData.error;
            return;
          }}
        }}
      }} catch (localErr) {{
        // Running as a standalone file:// HTML page without the local proxy server
      }}

      statusEl.className = 'status-msg info';
      statusEl.innerHTML =
        `To connect live from the browser (bypassing self-signed SSL &amp; CORS), start the built-in server:<br/>` +
        `<code style="color:#fff; display:block; margin-top:5px;">python3 unifi_mapper.py --serve</code>` +
        `Or run the CLI command above directly.`;
    }}

    /* ============================================================================
       Pre-Planning Studio: Pre-VLANning, Pre-Addressing (IPAM), & Layout Builder
       ============================================================================ */
    const PLAN_PALETTE = [
      '#3b82f6', '#10b981', '#8b5cf6', '#f59e0b', '#ef4444',
      '#06b6d4', '#ec4899', '#84cc16', '#f97316', '#14b8a6'
    ];

    function recomputeTopologyLayersAndLinks() {{
      const allVlanIds = TOPOLOGY.vlans.map(v => v.vlan_id).sort((a, b) => a - b);
      const devByMac = {{}};
      TOPOLOGY.devices.forEach(d => {{
        devByMac[d.mac] = d;
        const activeSet = new Set();
        d.ports.forEach(p => {{
          if (p.mode === 'wan') return;
          p.allowed_vlans = Array.from(new Set(
            (p.native_vlan !== null && p.native_vlan !== undefined ? [p.native_vlan] : []).concat(p.tagged_vlans || [])
          )).sort((a, b) => a - b);
          p.allowed_vlans.forEach(v => activeSet.add(v));
        }});
        (d.vaps || []).forEach(vap => activeSet.add(vap.vlan_id));
        d.active_vlans = Array.from(activeSet).sort((a, b) => a - b);
        d.ports_with_blocks = d.ports.filter(pt => (pt.blocked_vlans || []).length > 0).length;
      }});

      // Rebuild links from device uplinks & clients
      const isolatedVlanIds = new Set(TOPOLOGY.vlans.filter(v => v.isolated).map(v => v.vlan_id));
      const newLinks = [];
      const seenPairs = new Set();
      TOPOLOGY.devices.forEach(d => {{
        const up = d.uplink || {{}};
        const upMac = (up.uplink_mac || '').toLowerCase();
        if (!upMac || !devByMac[upMac]) return;
        const parentDev = devByMac[upMac];
        const pairKey = [d.mac, upMac].sort().join('|');
        if (seenPairs.has(pairKey)) return;
        seenPairs.add(pairKey);

        const parentPort = parentDev.ports.find(p => p.port_idx === up.uplink_remote_port);
        const localPort = d.ports.find(p => p.port_idx === up.port_idx);

        let allowed = allVlanIds.slice();
        let blocked = [];
        let nativeVlan = 1;
        let taggedVlans = [];

        if (parentPort && localPort) {{
          const localAllowed = new Set(localPort.allowed_vlans || []);
          allowed = (parentPort.allowed_vlans || []).filter(v => localAllowed.has(v));
          const blockedSet = new Set([...(parentPort.blocked_vlans || []), ...(localPort.blocked_vlans || [])]);
          blocked = Array.from(blockedSet).sort((a, b) => a - b);
          nativeVlan = parentPort.native_vlan;
          taggedVlans = allowed.filter(v => v !== nativeVlan);
        }} else if (parentPort) {{
          allowed = parentPort.allowed_vlans || [];
          blocked = parentPort.blocked_vlans || [];
          nativeVlan = parentPort.native_vlan;
          taggedVlans = parentPort.tagged_vlans || [];
        }}

        const speedMbps = Number(up.speed || (parentPort && parentPort.speed) || 1000);
        const maxSpeedMbps = Number(
          up.max_speed ||
          Math.max(
            (parentPort && parentPort.max_speed) || speedMbps,
            (localPort && localPort.max_speed) || speedMbps
          )
        );
        const medium = up.media || (parentPort && parentPort.media) || (speedMbps >= 10000 ? 'SFP+ DAC Twinax (10G)' : (speedMbps >= 2500 ? 'Cat6A RJ45 (2.5GBASE-T)' : 'Cat6 RJ45 Copper (1000BASE-T)'));
        const tpMbps = Number(up.throughput_mbps !== undefined ? up.throughput_mbps : ((parentPort && parentPort.throughput_mbps) || 120));

        let downstreamCap = 0;
        if (d.role === 'ap') {{
          downstreamCap = TOPOLOGY.clients
            .filter(c => !c.is_wired && (c.parent_mac || '').toLowerCase() === d.mac)
            .reduce((acc, c) => acc + Number(c.speed || 866), 0);
        }} else {{
          downstreamCap = d.ports
            .filter(p => p.up && p.port_idx !== up.port_idx)
            .reduce((acc, p) => acc + Number(p.speed || 0), 0);
        }}

        const oversub = speedMbps > 0 && downstreamCap > speedMbps ? Number((downstreamCap / speedMbps).toFixed(2)) : 1.0;
        const utilPct = speedMbps > 0 ? Number(((tpMbps / speedMbps) * 100).toFixed(1)) : 0.0;

        let isBottleneck = false;
        let severity = 'optimal';
        const reasons = [];

        if (utilPct >= 80) {{
          isBottleneck = true;
          severity = 'critical';
          reasons.push(`High link saturation (${{utilPct}}% of ${{formatLinkSpeed(speedMbps)}})`);
        }} else if (utilPct >= 65) {{
          isBottleneck = true;
          severity = 'warning';
          reasons.push(`Elevated throughput utilization (${{utilPct}}% of ${{formatLinkSpeed(speedMbps)}})`);
        }}

        if (oversub >= 2.2) {{
          isBottleneck = true;
          if (severity !== 'critical' && oversub >= 3.0) severity = 'critical';
          else if (severity === 'optimal') severity = 'warning';
          reasons.push(`${{oversub}}:1 Uplink Oversubscription (${{formatLinkSpeed(downstreamCap)}} downstream → ${{formatLinkSpeed(speedMbps)}} uplink)`);
        }}

        if (maxSpeedMbps > speedMbps) {{
          isBottleneck = true;
          if (severity === 'optimal') severity = 'warning';
          reasons.push(`Sub-optimal negotiated speed: ${{formatLinkSpeed(speedMbps)}} on ${{formatLinkSpeed(maxSpeedMbps)}}-capable port (${{medium}})`);
        }}

        const isoCarried = allowed.filter(v => isolatedVlanIds.has(v));
        const srcActive = new Set(parentDev.active_vlans || allVlanIds);
        const truncVlans = blocked.filter(v => srcActive.has(v));
        const truncIsoVlans = truncVlans.filter(v => isolatedVlanIds.has(v));
        const isDedIso = (allowed.length === 1 && isolatedVlanIds.has(allowed[0])) || Boolean(up.dedicated_isolated_vlan);
        const dedIsoVlan = up.dedicated_isolated_vlan || ((allowed.length === 1 && isolatedVlanIds.has(allowed[0])) ? allowed[0] : null);

        newLinks.push({{
          id: `link_${{parentDev.mac}}_${{d.mac}}`,
          kind: 'infrastructure',
          source: parentDev.mac,
          source_name: parentDev.name,
          source_port: up.uplink_remote_port,
          source_port_name: parentPort ? parentPort.name : `Port ${{up.uplink_remote_port}}`,
          target: d.mac,
          target_name: d.name,
          target_port: up.port_idx,
          target_port_name: localPort ? localPort.name : `Port ${{up.port_idx}}`,
          speed: speedMbps,
          max_speed: maxSpeedMbps,
          medium: medium,
          throughput_mbps: tpMbps,
          utilization_pct: utilPct,
          downstream_capacity_mbps: downstreamCap,
          oversubscription_ratio: oversub,
          is_bottleneck: isBottleneck,
          bottleneck_severity: severity,
          bottleneck_reason: reasons.length ? reasons.join(' • ') : 'Optimal link capacity & medium',
          native_vlan: nativeVlan,
          tagged_vlans: taggedVlans,
          allowed_vlans: allowed,
          blocked_vlans: blocked,
          isolated_vlans_carried: isoCarried,
          truncated_vlans: truncVlans,
          truncated_isolated_vlans: truncIsoVlans,
          is_dedicated_isolated_line: isDedIso,
          dedicated_isolated_vlan: dedIsoVlan
        }});
      }});

      const clientByMac = {{}};
      TOPOLOGY.clients.forEach(cl => {{
        clientByMac[(cl.mac || '').toLowerCase()] = cl;
      }});

      TOPOLOGY.clients.forEach(cl => {{
        const vmHostMac = (cl.vm_host_mac || '').toLowerCase();
        const hostCl = vmHostMac ? clientByMac[vmHostMac] : null;
        const parentMac = (cl.parent_mac || '').toLowerCase();
        const parentDev = devByMac[parentMac];
        const parentPort = (parentDev && cl.parent_port) ? parentDev.ports.find(p => p.port_idx === cl.parent_port) : null;
        const clVlan = cl.vlan_id;

        if (hostCl) {{
          const hostDev = devByMac[(hostCl.parent_mac || '').toLowerCase()];
          const hostPort = (hostDev && hostCl.parent_port) ? hostDev.ports.find(p => p.port_idx === hostCl.parent_port) : null;
          const vSpeed = Number(cl.speed || 10000);
          const vTp = Number(cl.throughput_mbps !== undefined ? cl.throughput_mbps : 250);
          const physSpeed = Number((hostPort && hostPort.speed) || hostCl.speed || 1000);
          const isBn = vSpeed > physSpeed && physSpeed <= 1000;
          const clIsIso = isolatedVlanIds.has(clVlan);

          newLinks.push({{
            id: `link_${{hostCl.id}}_${{cl.id}}`,
            kind: 'vm_guest_link',
            source: hostCl.id,
            source_name: hostCl.name,
            source_port: cl.parent_port,
            source_port_name: hostCl.vswitch || 'vmbr0',
            target: cl.id,
            target_name: cl.name,
            target_port: null,
            target_port_name: cl.k8s_cni || 'VirtIO vNIC',
            speed: vSpeed,
            max_speed: vSpeed,
            medium: cl.medium || 'VirtIO vSwitch Bridge (vmbr0)',
            throughput_mbps: vTp,
            utilization_pct: vSpeed > 0 ? Number(((vTp / vSpeed) * 100).toFixed(1)) : 0,
            downstream_capacity_mbps: vSpeed,
            oversubscription_ratio: physSpeed > 0 ? Number((vSpeed / physSpeed).toFixed(1)) : 1.0,
            is_bottleneck: isBn,
            bottleneck_severity: isBn ? 'warning' : 'optimal',
            bottleneck_reason: isBn
              ? `${{formatLinkSpeed(vSpeed)}} VirtIO vNIC constrained by Hypervisor's ${{formatLinkSpeed(physSpeed)}} physical switch trunk`
              : 'High-speed VirtIO vSwitch guest link',
            native_vlan: hostPort ? hostPort.native_vlan : clVlan,
            tagged_vlans: hostPort ? hostPort.tagged_vlans : [],
            allowed_vlans: hostPort ? hostPort.allowed_vlans : [clVlan],
            blocked_vlans: hostPort ? hostPort.blocked_vlans : allVlanIds.filter(v => v !== clVlan),
            isolated_vlans_carried: clIsIso ? [clVlan] : [],
            truncated_vlans: hostPort ? hostPort.blocked_vlans : [],
            truncated_isolated_vlans: hostPort ? (hostPort.blocked_vlans || []).filter(v => isolatedVlanIds.has(v)) : [],
            is_dedicated_isolated_line: clIsIso,
            dedicated_isolated_vlan: clIsIso ? clVlan : null,
            client_vlan: clVlan,
            vm_host_mac: vmHostMac
          }});
          return;
        }}

        if (!parentMac || !parentDev) return;

        const speedMbps = Number((cl.is_wired && parentPort && parentPort.speed) || cl.speed || 1000);
        const maxSpeedMbps = Number((parentPort && parentPort.max_speed) || speedMbps);
        const medium = (cl.is_wired && parentPort && parentPort.media) || cl.medium || (cl.is_wired ? 'Cat6 RJ45 Copper (1000BASE-T)' : 'WiFi 6 5GHz (80MHz)');
        let tpMbps = Number(cl.throughput_mbps !== undefined ? cl.throughput_mbps : ((parentPort && parentPort.throughput_mbps) || 25));

        const hostedVms = TOPOLOGY.clients.filter(v => (v.vm_host_mac || '').toLowerCase() === (cl.mac || '').toLowerCase());
        let downstreamCap = speedMbps;
        if (hostedVms.length > 0) {{
          const vmTpSum = hostedVms.reduce((acc, v) => acc + Number(v.throughput_mbps || 250), 0);
          tpMbps = Math.max(tpMbps, vmTpSum);
          downstreamCap = hostedVms.reduce((acc, v) => acc + Number(v.speed || 10000), 0);
        }}

        const oversub = speedMbps > 0 && downstreamCap > speedMbps ? Number((downstreamCap / speedMbps).toFixed(1)) : 1.0;
        const utilPct = speedMbps > 0 ? Number(((tpMbps / speedMbps) * 100).toFixed(1)) : 0.0;

        let isBottleneck = false;
        let severity = 'optimal';
        const reasons = [];

        if (hostedVms.length > 0 && speedMbps <= 1000) {{
          isBottleneck = true;
          severity = 'critical';
          reasons.push(`Hypervisor Trunk Bottleneck: ${{hostedVms.length}} VMs/K8s nodes (${{Math.round(tpMbps)}} Mbps active demand / ${{formatLinkSpeed(downstreamCap)}} vSwitch) choke on 1GbE RJ45 trunk — upgrade to 10G SFP+ DAC`);
        }} else if (utilPct >= 80) {{
          isBottleneck = true;
          severity = utilPct >= 90 ? 'critical' : 'warning';
          reasons.push(`High link utilization (${{utilPct}}% / ${{Math.round(tpMbps)}} Mbps on ${{formatLinkSpeed(speedMbps)}} ${{shortMediumLabel(medium)}})`);
        }} else if (cl.is_wired && speedMbps <= 100 && maxSpeedMbps >= 1000) {{
          isBottleneck = true;
          severity = 'warning';
          reasons.push(`Fast Ethernet 100 Mbps speed limit on ${{formatLinkSpeed(maxSpeedMbps)}} switch port (${{medium}})`);
        }}

        const clAllowed = parentPort ? parentPort.allowed_vlans : [clVlan];
        const clBlocked = parentPort ? parentPort.blocked_vlans : allVlanIds.filter(v => v !== clVlan);
        const clIsIso = isolatedVlanIds.has(clVlan);
        const clIsoCarried = clAllowed.filter(v => isolatedVlanIds.has(v));
        if (clIsIso && !clIsoCarried.includes(clVlan)) clIsoCarried.push(clVlan);
        const srcAct = new Set(parentDev.active_vlans || allVlanIds);
        const clTrunc = (clBlocked || []).filter(v => srcAct.has(v));
        const clTruncIso = clTrunc.filter(v => isolatedVlanIds.has(v));
        const clIsDedIso = clIsIso && hostedVms.length === 0 && (clAllowed.length === 1 || !cl.is_wired);

        newLinks.push({{
          id: `link_${{parentMac}}_${{cl.mac}}`,
          kind: cl.is_wired ? 'wired_client' : 'wireless_client',
          source: parentMac,
          source_name: parentDev.name,
          source_port: cl.parent_port,
          source_port_name: parentPort ? parentPort.name : (cl.essid ? `WiFi (${{cl.essid}})` : 'WiFi'),
          target: cl.id,
          target_name: cl.name,
          target_port: null,
          target_port_name: cl.is_wired ? 'NIC' : `SSID: ${{cl.essid || 'WiFi'}}`,
          speed: speedMbps,
          max_speed: maxSpeedMbps,
          medium: medium,
          throughput_mbps: tpMbps,
          utilization_pct: utilPct,
          downstream_capacity_mbps: downstreamCap,
          oversubscription_ratio: oversub,
          is_bottleneck: isBottleneck,
          bottleneck_severity: severity,
          bottleneck_reason: reasons.length ? reasons.join(' • ') : 'Optimal endpoint link speed & medium',
          native_vlan: parentPort ? parentPort.native_vlan : clVlan,
          tagged_vlans: parentPort ? parentPort.tagged_vlans : [],
          allowed_vlans: clAllowed,
          blocked_vlans: clBlocked,
          isolated_vlans_carried: clIsoCarried,
          truncated_vlans: clTrunc,
          truncated_isolated_vlans: clTruncIso,
          is_dedicated_isolated_line: clIsDedIso,
          dedicated_isolated_vlan: clIsDedIso ? clVlan : null,
          client_vlan: clVlan
        }});
      }});

      TOPOLOGY.links = newLinks;

      // Recompute vlan_layers summary
      const newLayers = {{}};
      TOPOLOGY.vlans.forEach(net => {{
        const vid = net.vlan_id;
        const nativePorts = [];
        const taggedPorts = [];
        const blockedPorts = [];

        TOPOLOGY.devices.forEach(dev => {{
          dev.ports.forEach(p => {{
            if (p.mode === 'wan') return;
            const entry = {{
              device_mac: dev.mac,
              device_name: dev.name,
              port_idx: p.port_idx,
              port_name: p.name,
              profile_name: p.profile_name,
              up: p.up
            }};
            if (p.native_vlan === vid) {{
              nativePorts.push(entry);
            }} else if ((p.tagged_vlans || []).includes(vid)) {{
              taggedPorts.push(entry);
            }} else if ((p.blocked_vlans || []).includes(vid)) {{
              blockedPorts.push(Object.assign({{}}, entry, {{
                reason: (p.block_reasons && p.block_reasons[vid]) || 'Planned port block / exclusion'
              }}));
            }}
          }});
        }});

        const vlanClients = TOPOLOGY.clients.filter(c => c.vlan_id === vid);
        newLayers[vid] = {{
          vlan_id: vid,
          name: net.name,
          subnet: net.subnet,
          color: net.color,
          isolated: net.isolated,
          native_port_count: nativePorts.length,
          tagged_port_count: taggedPorts.length,
          blocked_port_count: blockedPorts.length,
          client_count: vlanClients.length,
          native_ports: nativePorts,
          tagged_ports: taggedPorts,
          blocked_ports: blockedPorts
        }};
      }});
      TOPOLOGY.vlan_layers = newLayers;
    }}

    function autoFillSubnetFromVlanId() {{
      const vidInput = document.getElementById('plan-vlan-id');
      if (!vidInput) return;
      const vid = parseInt(vidInput.value, 10);
      if (!vid || vid < 1 || vid > 4094) return;
      const oct = vid <= 254 ? vid : (vid % 254);
      document.getElementById('plan-vlan-subnet').value = `10.10.${{oct}}.1/24`;
      document.getElementById('plan-vlan-dhcp').value = `10.10.${{oct}}.50 - 10.10.${{oct}}.250`;
    }}

    function addPlannedVlan() {{
      const vid = parseInt(document.getElementById('plan-vlan-id').value, 10);
      const name = document.getElementById('plan-vlan-name').value.trim();
      const subnet = document.getElementById('plan-vlan-subnet').value.trim() || `10.10.${{vid}}.1/24`;
      const dhcp = document.getElementById('plan-vlan-dhcp').value.trim() || 'Auto DHCP';
      const domain = document.getElementById('plan-vlan-domain').value.trim() || `vlan${{vid}}.lan`;
      const isolated = document.getElementById('plan-vlan-isolated').value === 'true';
      const defaultPortPolicy = document.getElementById('plan-vlan-port-policy').value; // 'trunk_tagged' or 'block_all'

      if (!vid || !name) {{
        alert('Please enter both a valid VLAN ID (1-4094) and a VLAN Name.');
        return;
      }}
      if (TOPOLOGY.vlans.some(v => v.vlan_id === vid)) {{
        alert(`VLAN ${{vid}} already exists in this topology.`);
        return;
      }}

      const color = PLAN_PALETTE[TOPOLOGY.vlans.length % PLAN_PALETTE.length];
      TOPOLOGY.vlans.push({{
        id: `net_planned_${{vid}}`,
        vlan_id: vid,
        name: name,
        purpose: isolated ? 'guest' : 'corporate',
        subnet: subnet,
        dhcp_enabled: true,
        dhcp_range: dhcp,
        domain_name: domain,
        isolated: isolated,
        igmp_snooping: true,
        color: color,
        planned: true
      }});
      TOPOLOGY.vlans.sort((a, b) => a.vlan_id - b.vlan_id);

      // Apply pre-VLANning policy across existing switch/gateway/AP ports
      TOPOLOGY.devices.forEach(dev => {{
        dev.ports.forEach(pt => {{
          if (pt.mode === 'wan') return;
          if (!pt.enabled || pt.mode === 'disabled') {{
            if (!pt.blocked_vlans.includes(vid)) pt.blocked_vlans.push(vid);
            pt.block_reasons[vid] = 'Port is disabled';
            return;
          }}
          if (defaultPortPolicy === 'trunk_tagged' && (pt.mode === 'trunk_all' || pt.mode === 'trunk_custom')) {{
            if (!pt.tagged_vlans.includes(vid)) pt.tagged_vlans.push(vid);
          }} else {{
            if (!pt.blocked_vlans.includes(vid)) pt.blocked_vlans.push(vid);
            if (!pt.block_reasons) pt.block_reasons = {{}};
            pt.block_reasons[vid] = 'Pre-planned VLAN blocked on access/restricted port';
          }}
        }});
      }});

      renderAll();
    }}

    function deletePlannedVlan(vlanId) {{
      if (TOPOLOGY.vlans.length <= 1) return;
      TOPOLOGY.vlans = TOPOLOGY.vlans.filter(v => v.vlan_id !== vlanId);
      TOPOLOGY.devices.forEach(dev => {{
        dev.ports.forEach(pt => {{
          pt.tagged_vlans = (pt.tagged_vlans || []).filter(v => v !== vlanId);
          pt.blocked_vlans = (pt.blocked_vlans || []).filter(v => v !== vlanId);
          if (pt.native_vlan === vlanId) pt.native_vlan = TOPOLOGY.vlans[0].vlan_id;
        }});
      }});
      if (selectedVlanId === vlanId) selectedVlanId = null;
      renderAll();
    }}

    function addPlannedInfrastructureDevice() {{
      const name = document.getElementById('plan-dev-name').value.trim();
      const role = document.getElementById('plan-dev-role').value;
      const model = document.getElementById('plan-dev-model').value.trim() || 'USW-Pro-24';
      const ip = document.getElementById('plan-dev-ip').value.trim() || '192.168.1.50';
      const portCount = Math.min(48, Math.max(1, parseInt(document.getElementById('plan-dev-ports').value, 10) || 8));
      const parentMac = document.getElementById('plan-dev-uplink-dev').value;
      const parentPortIdx = parseInt(document.getElementById('plan-dev-uplink-port').value, 10) || 1;
      const defaultNativeVlan = parseInt(document.getElementById('plan-dev-native-vlan').value, 10) || 1;

      if (!name) {{
        alert('Please enter a name for the planned infrastructure device.');
        return;
      }}

      const macSuffix = Math.floor(10 + Math.random() * 89);
      const newMac = `f4:92:bf:99:${{macSuffix}}:${{Math.floor(10 + Math.random() * 89)}}`;
      const allVlanIds = TOPOLOGY.vlans.map(v => v.vlan_id);

      const ports = [];
      for (let i = 1; i <= portCount; i++) {{
        const isUplinkPort = (i === portCount && parentMac);
        const tagged = allVlanIds.filter(v => v !== defaultNativeVlan);
        ports.push({{
          port_idx: i,
          name: isUplinkPort ? `Port ${{i}} - Planned Uplink` : `Port ${{i}} (Planned)`,
          enabled: true,
          up: isUplinkPort,
          speed: isUplinkPort ? 10000 : 1000,
          poe_enable: role !== 'gateway',
          poe_power: 0,
          stp_state: 'forwarding',
          mode: 'trunk_all',
          profile_name: 'Planned Full Trunk',
          native_vlan: defaultNativeVlan,
          tagged_vlans: tagged,
          allowed_vlans: allVlanIds.slice(),
          blocked_vlans: [],
          block_reasons: {{}},
          connected_items: []
        }});
      }}

      const newDev = {{
        id: `dev_planned_${{Date.now()}}`,
        mac: newMac,
        name: name + ' [PLANNED]',
        model: model,
        type: role === 'gateway' ? 'udm' : (role === 'ap' ? 'uap' : 'usw'),
        role: role,
        ip: ip,
        version: 'Planned',
        online: true,
        planned: true,
        hardware_limits: {{
          ports: portCount,
          max_speed_mbps: devMaxSpeed,
          poe: doesDeviceProvidePoe({{ model: model, ports: [] }}),
          sfp_plus: devMaxSpeed >= 10000,
        }},
        uplink: parentMac ? {{
          uplink_mac: parentMac,
          uplink_remote_port: parentPortIdx,
          port_idx: portCount,
          speed: uplinkSpeed,
          media: uplinkMedia,
          type: 'wire'
        }} : {{}},
        ports: ports,
        vaps: [],
        active_vlans: allVlanIds.slice(),
        ports_with_blocks: 0
      }};

      TOPOLOGY.devices.push(newDev);

      // Place on canvas near parent or center without overlapping any existing blocks
      Object.keys(layerNodePositions).forEach(k => {{
        const pPos = (parentMac && layerNodePositions[k][parentMac]) || {{ x: 520, y: 240 }};
        findNonOverlappingSpot(layerNodePositions[k], newMac, pPos.x + 140, pPos.y + 165);
      }});
      savePositions();
      selectedNodeId = newMac;
      renderAll();
    }}

    function addPlannedClient() {{
      const name = document.getElementById('plan-cl-name').value.trim();
      const ip = document.getElementById('plan-cl-ip').value.trim();
      const vlanId = parseInt(document.getElementById('plan-cl-vlan').value, 10);
      const swMac = document.getElementById('plan-cl-dev').value;
      const swPort = parseInt(document.getElementById('plan-cl-port').value, 10) || 1;

      if (!name || !ip) {{
        alert('Please enter a hostname/label and pre-allocated IP address for the planned endpoint.');
        return;
      }}

      const vObj = getVlanById(vlanId);
      const mac = `02:99:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}`;
      const clId = `client_${{mac}}`;

      TOPOLOGY.clients.push({{
        id: clId,
        mac: mac,
        name: name + ' [PLANNED]',
        hostname: name.toLowerCase().replace(/[^a-z0-9-]/g, '-'),
        ip: ip,
        vlan_id: vlanId,
        vlan_name: vObj.name,
        vlan_color: vObj.color,
        is_wired: true,
        parent_mac: swMac,
        parent_port: swPort,
        essid: '',
        signal: null,
        planned: true
      }});

      Object.keys(layerNodePositions).forEach(k => {{
        const pPos = (swMac && layerNodePositions[k][swMac]) || {{ x: 500, y: 420 }};
        findNonOverlappingSpot(layerNodePositions[k], clId, pPos.x, pPos.y + 135);
      }});
      savePositions();
      renderAll();
    }}

    function cyclePortVlanState(devMac, portIdx, vlanId) {{
      const dev = TOPOLOGY.devices.find(d => d.mac === devMac);
      if (!dev) return;
      const pt = dev.ports.find(p => p.port_idx === portIdx);
      if (!pt) return;

      if (!pt.tagged_vlans) pt.tagged_vlans = [];
      if (!pt.blocked_vlans) pt.blocked_vlans = [];
      if (!pt.block_reasons) pt.block_reasons = {{}};

      // Cycle: Native -> Tagged -> Blocked -> Native
      if (pt.native_vlan === vlanId) {{
        // Move from Native to Tagged
        const fallback = TOPOLOGY.vlans.find(v => v.vlan_id !== vlanId);
        pt.native_vlan = fallback ? fallback.vlan_id : null;
        if (!pt.tagged_vlans.includes(vlanId)) pt.tagged_vlans.push(vlanId);
        pt.blocked_vlans = pt.blocked_vlans.filter(v => v !== vlanId);
      }} else if (pt.tagged_vlans.includes(vlanId)) {{
        // Move from Tagged to Blocked
        pt.tagged_vlans = pt.tagged_vlans.filter(v => v !== vlanId);
        if (!pt.blocked_vlans.includes(vlanId)) pt.blocked_vlans.push(vlanId);
        pt.block_reasons[vlanId] = 'Blocked in Pre-Planning Studio';
      }} else {{
        // Move from Blocked to Native (demoting old native to tagged)
        const oldNative = pt.native_vlan;
        if (oldNative !== null && oldNative !== undefined && oldNative !== vlanId) {{
          if (!pt.tagged_vlans.includes(oldNative) && !pt.blocked_vlans.includes(oldNative)) {{
            pt.tagged_vlans.push(oldNative);
          }}
        }}
        pt.native_vlan = vlanId;
        pt.tagged_vlans = pt.tagged_vlans.filter(v => v !== vlanId);
        pt.blocked_vlans = pt.blocked_vlans.filter(v => v !== vlanId);
        delete pt.block_reasons[vlanId];
      }}

      pt.mode = pt.blocked_vlans.length > 0 ? 'trunk_custom' : 'trunk_all';
      pt.profile_name = 'Pre-Planned Custom Port';
      renderAll();
    }}

    function setPortQuickPreset(devMac, portIdx, preset, accessVlanId) {{
      const dev = TOPOLOGY.devices.find(d => d.mac === devMac);
      if (!dev) return;
      const pt = dev.ports.find(p => p.port_idx === portIdx);
      if (!pt) return;

      const allVlanIds = TOPOLOGY.vlans.map(v => v.vlan_id);
      const isolatedIds = TOPOLOGY.vlans.filter(v => v.isolated).map(v => v.vlan_id);
      if (preset === 'full_trunk') {{
        const nv = pt.native_vlan || allVlanIds[0] || 1;
        pt.native_vlan = nv;
        pt.tagged_vlans = allVlanIds.filter(v => v !== nv);
        pt.blocked_vlans = [];
        pt.block_reasons = {{}};
        pt.mode = 'trunk_all';
        pt.profile_name = 'Planned Full Trunk (All VLANs)';
      }} else if (preset === 'access_only') {{
        const nv = accessVlanId || pt.native_vlan || allVlanIds[0] || 1;
        pt.native_vlan = nv;
        pt.tagged_vlans = [];
        pt.blocked_vlans = allVlanIds.filter(v => v !== nv);
        pt.block_reasons = {{}};
        pt.blocked_vlans.forEach(bv => {{
          pt.block_reasons[bv] = `Truncated by Access-Only Port Plan (VLAN ${{nv}} Only)`;
        }});
        pt.mode = 'access';
        pt.profile_name = `Planned Access Only (VLAN ${{nv}})`;
      }} else if (preset === 'truncate_isolated') {{
        const nv = (pt.native_vlan && !isolatedIds.includes(pt.native_vlan)) ? pt.native_vlan : 1;
        pt.native_vlan = nv;
        pt.tagged_vlans = allVlanIds.filter(v => v !== nv && !isolatedIds.includes(v));
        pt.blocked_vlans = isolatedIds.slice();
        if (!pt.block_reasons) pt.block_reasons = {{}};
        pt.blocked_vlans.forEach(bv => {{
          pt.block_reasons[bv] = `Isolated VLAN ${{bv}} truncated (pruned) at trunk boundary`;
        }});
        pt.mode = 'trunk_custom';
        pt.profile_name = 'Trunk (Isolated VLANs Truncated)';
      }} else if (preset === 'dedicated_isolated') {{
        const isoVid = accessVlanId || isolatedIds[0] || pt.native_vlan || 30;
        pt.native_vlan = isoVid;
        pt.tagged_vlans = [];
        pt.blocked_vlans = allVlanIds.filter(v => v !== isoVid);
        pt.block_reasons = {{}};
        pt.blocked_vlans.forEach(bv => {{
          pt.block_reasons[bv] = `Truncated — Port is a Dedicated Isolated VLAN ${{isoVid}} Line`;
        }});
        pt.mode = 'access';
        pt.profile_name = `Dedicated Isolated Line (VLAN ${{isoVid}} Only)`;
      }}
      renderAll();
    }}

    function doesSubtreeUtilizeVlan(rootDevMac, vlanId, visited = new Set()) {{
      if (visited.has(rootDevMac)) return false;
      visited.add(rootDevMac);
      const dev = TOPOLOGY.devices.find(d => d.mac === rootDevMac);
      if (!dev) return false;

      // Direct clients or hosted VMs on this device utilizing vlanId
      const directClients = TOPOLOGY.clients.filter(c => (c.parent_mac || '').toLowerCase() === rootDevMac);
      if (directClients.some(c => c.vlan_id === vlanId)) return true;

      // Wireless VAPs broadcasting this VLAN on this AP
      if ((dev.vaps || []).some(vap => vap.vlan_id === vlanId)) return true;

      // Any non-uplink access port on this switch natively assigned to vlanId
      const upLocalPort = dev.uplink ? dev.uplink.port_idx : null;
      const childUplinkPorts = new Set(
        TOPOLOGY.devices
          .filter(ch => ch.uplink && (ch.uplink.uplink_mac || '').toLowerCase() === rootDevMac)
          .map(ch => ch.uplink.uplink_remote_port)
      );
      if (dev.ports.some(p => p.port_idx !== upLocalPort && !childUplinkPorts.has(p.port_idx) && p.native_vlan === vlanId)) {{
        return true;
      }}

      // Recurse into child infrastructure devices
      const children = TOPOLOGY.devices.filter(ch => ch.uplink && (ch.uplink.uplink_mac || '').toLowerCase() === rootDevMac);
      return children.some(ch => doesSubtreeUtilizeVlan(ch.mac, vlanId, visited));
    }}

    function truncateVlanOnUnusedTrunks(vlanId, skipRender) {{
      const vObj = getVlanById(vlanId);
      TOPOLOGY.devices.forEach(childDev => {{
        const up = childDev.uplink || {{}};
        const parentMac = (up.uplink_mac || '').toLowerCase();
        if (!parentMac) return;
        const parentDev = TOPOLOGY.devices.find(d => d.mac === parentMac);
        if (!parentDev) return;

        const neededDownstream = doesSubtreeUtilizeVlan(childDev.mac, vlanId);
        if (!neededDownstream) {{
          const pPort = parentDev.ports.find(p => p.port_idx === up.uplink_remote_port);
          const cPort = childDev.ports.find(p => p.port_idx === up.port_idx);
          [pPort, cPort].forEach(pt => {{
            if (!pt || pt.native_vlan === vlanId) return;
            pt.tagged_vlans = (pt.tagged_vlans || []).filter(v => v !== vlanId);
            if (!pt.blocked_vlans) pt.blocked_vlans = [];
            if (!pt.blocked_vlans.includes(vlanId)) pt.blocked_vlans.push(vlanId);
            if (!pt.block_reasons) pt.block_reasons = {{}};
            pt.block_reasons[vlanId] = `VLAN ${{vlanId}} (${{vObj.name}}) auto-truncated: no downstream nodes utilize this isolated VLAN`;
            pt.mode = 'trunk_custom';
          }});
        }}
      }});

      // Also truncate isolated VLANs on Hypervisor trunk ports if no VM on that hypervisor uses vlanId
      TOPOLOGY.clients.filter(c => c.node_type === 'hypervisor').forEach(hyp => {{
        const sw = TOPOLOGY.devices.find(d => d.mac === (hyp.parent_mac || '').toLowerCase());
        const pt = sw ? sw.ports.find(p => p.port_idx === hyp.parent_port) : null;
        if (!pt || pt.native_vlan === vlanId) return;
        const usedByVm = hyp.vlan_id === vlanId || TOPOLOGY.clients.some(
          vm => (vm.vm_host_mac || '').toLowerCase() === (hyp.mac || '').toLowerCase() && vm.vlan_id === vlanId
        );
        if (!usedByVm) {{
          pt.tagged_vlans = (pt.tagged_vlans || []).filter(v => v !== vlanId);
          if (!pt.blocked_vlans) pt.blocked_vlans = [];
          if (!pt.blocked_vlans.includes(vlanId)) pt.blocked_vlans.push(vlanId);
          if (!pt.block_reasons) pt.block_reasons = {{}};
          pt.block_reasons[vlanId] = `VLAN ${{vlanId}} (${{vObj.name}}) truncated on Hypervisor trunk`;
          pt.mode = 'trunk_custom';
        }}
      }});

      if (!skipRender) renderAll();
    }}

    function autoTruncateAllIsolatedVlans() {{
      const isoVlans = TOPOLOGY.vlans.filter(v => v.isolated);
      isoVlans.forEach(v => truncateVlanOnUnusedTrunks(v.vlan_id, true));
      renderAll();
    }}

    function toggleVlanIsolation(vlanId) {{
      const v = TOPOLOGY.vlans.find(x => x.vlan_id === vlanId);
      if (!v) return;
      v.isolated = !v.isolated;
      renderAll();
    }}

    function exportPlannedBlueprintJson() {{
      const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(TOPOLOGY, null, 2));
      const a = document.createElement('a');
      a.setAttribute('href', dataStr);
      a.setAttribute('download', `unifi_planned_blueprint_${{TOPOLOGY.metadata.site}}.json`);
      document.body.appendChild(a);
      a.click();
      a.remove();
    }}

    const IMPORT_VLAN_PALETTE = [
      '#3b82f6', '#10b981', '#8b5cf6', '#f59e0b', '#ef4444',
      '#06b6d4', '#ec4899', '#84cc16', '#f97316', '#14b8a6'
    ];

    function exportVlansJson() {{
      const site = ((TOPOLOGY.metadata || {{}}).site || 'default').replace(/[^a-zA-Z0-9_-]/g, '_');
      const payload = {{
        site: (TOPOLOGY.metadata || {{}}).site || 'default',
        exported_at: new Date().toISOString(),
        vlans: TOPOLOGY.vlans || []
      }};
      triggerFileDownload(`unifi_vlans_${{site}}.json`, 'application/json;charset=utf-8;', JSON.stringify(payload, null, 2));
    }}

    function triggerImportVlans() {{
      const input = document.getElementById('import-vlans-file');
      if (input) {{
        input.value = '';
        input.click();
      }}
    }}

    function handleImportVlansFile(event) {{
      const file = event.target.files && event.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = function(e) {{
        try {{
          const parsed = JSON.parse(e.target.result);
          const rawList = Array.isArray(parsed)
            ? parsed
            : (Array.isArray(parsed.vlans) ? parsed.vlans : null);
          if (!rawList) {{
            alert('Invalid VLANs JSON: expected an array or an object with a "vlans" array.');
            return;
          }}

          let added = 0;
          let updated = 0;
          rawList.forEach((item, idx) => {{
            const vid = parseInt(item.vlan_id ?? item.vlan, 10);
            if (isNaN(vid) || vid < 1 || vid > 4094) return;
            const norm = {{
              id: item.id || item._id || `vlan_${{vid}}`,
              vlan_id: vid,
              name: item.name || `VLAN ${{vid}}`,
              purpose: item.purpose || 'corporate',
              subnet: item.subnet || item.ip_subnet || '',
              dhcp_enabled: item.dhcp_enabled !== undefined ? !!item.dhcp_enabled : !!item.dhcpd_enabled,
              dhcp_start: item.dhcp_start || item.dhcpd_start || '',
              dhcp_stop: item.dhcp_stop || item.dhcpd_stop || '',
              domain_name: item.domain_name || '',
              isolated: item.isolated !== undefined ? !!item.isolated : !!item.network_isolation_enabled,
              igmp_snooping: !!item.igmp_snooping,
              color: item.color || IMPORT_VLAN_PALETTE[TOPOLOGY.vlans.length % IMPORT_VLAN_PALETTE.length],
              planned: item.planned !== undefined ? !!item.planned : true,
            }};
            const existingIdx = TOPOLOGY.vlans.findIndex(v => v.vlan_id === vid);
            if (existingIdx >= 0) {{
              TOPOLOGY.vlans[existingIdx] = {{ ...TOPOLOGY.vlans[existingIdx], ...norm }};
              updated++;
            }} else {{
              TOPOLOGY.vlans.push(norm);
              added++;
            }}
          }});

          TOPOLOGY.vlans.sort((a, b) => a.vlan_id - b.vlan_id);
          renderAll();
          alert(`Imported VLANs from ${{file.name}}: ${{added}} added, ${{updated}} updated.`);
        }} catch (err) {{
          alert('Failed to parse VLANs JSON: ' + err.message);
        }}
      }};
      reader.readAsText(file);
    }}

    function renderPlanningStudio() {{
      const container = document.getElementById('planning-container');
      if (!container) return;

      const vlanOptionsHtml = TOPOLOGY.vlans.map(v =>
        `<option value="${{v.vlan_id}}">VLAN ${{v.vlan_id}} — ${{v.name}} (${{v.subnet}})</option>`
      ).join('');

      const deviceOptionsHtml = TOPOLOGY.devices.map(d =>
        `<option value="${{d.mac}}">${{d.name}} (${{d.ip}})</option>`
      ).join('');

      const hypervisors = TOPOLOGY.clients.filter(c => c.node_type === 'hypervisor');
      const hypervisorOptionsHtml = hypervisors.length
        ? hypervisors.map(h => `<option value="${{h.mac}}">${{h.name}} (${{h.ip}} • ${{h.vswitch || 'vmbr0'}})</option>`).join('')
        : `<option value="">None (Direct Bare-Metal Switch Port)</option>`;

      const vmAndK8sNodes = TOPOLOGY.clients.filter(c =>
        c.node_type === 'hypervisor' || c.node_type === 'vm' || c.node_type === 'k8s_control_plane' || c.node_type === 'k8s_worker' || c.vm_host_mac || c.k8s_cluster
      );

      const vmK8sRowsHtml = vmAndK8sNodes.map(c => {{
        const vObj = getVlanById(c.vlan_id);
        const hostHyp = c.vm_host_mac ? TOPOLOGY.clients.find(h => h.mac === c.vm_host_mac) : null;
        const swMac = hostHyp ? hostHyp.parent_mac : c.parent_mac;
        const swPortIdx = hostHyp ? hostHyp.parent_port : c.parent_port;
        const swDev = TOPOLOGY.devices.find(d => d.mac === swMac);
        const swPortObj = swDev ? swDev.ports.find(p => p.port_idx === swPortIdx) : null;

        let trunkStatusHtml = '<span style="color:#10b981; font-weight:700;">&#x2714; Allowed on Port</span>';
        if (swPortObj) {{
          const isNative = swPortObj.native_vlan === c.vlan_id;
          const isTagged = (swPortObj.tagged_vlans || []).includes(c.vlan_id);
          if (isNative) {{
            trunkStatusHtml = `<span style="color:#34d399; font-weight:700;">&#x2714; Native (Untagged) on P${{swPortIdx}}</span>`;
          }} else if (isTagged) {{
            trunkStatusHtml = `<span style="color:#60a5fa; font-weight:700;">&#x2714; 802.1Q Tagged on P${{swPortIdx}}</span>`;
          }} else {{
            trunkStatusHtml = `
              <span style="color:#f87171; font-weight:700;">&#x26D4; VLAN ${{c.vlan_id}} BLOCKED on P${{swPortIdx}}!</span>
              <button class="btn-mini" style="margin-left:6px; border-color:#34d399; color:#34d399;"
                      onclick="allowVlanOnPortQuick('${{swMac}}', ${{swPortIdx}}, ${{c.vlan_id}})">
                Allow Tagged on P${{swPortIdx}}
              </button>
            `;
          }}
        }}

        let badgeColor = '#64748b';
        let badgeLabel = 'HOST';
        if (c.node_type === 'hypervisor') {{ badgeColor = '#d97706'; badgeLabel = 'HYPERVISOR'; }}
        else if (c.node_type === 'k8s_control_plane') {{ badgeColor = '#2563eb'; badgeLabel = 'K8S CONTROL PLANE'; }}
        else if (c.node_type === 'k8s_worker') {{ badgeColor = '#0284c7'; badgeLabel = 'K8S WORKER'; }}
        else if (c.node_type === 'vm') {{ badgeColor = '#7c3aed'; badgeLabel = 'VM GUEST'; }}

        const computeSpec = c.node_type === 'hypervisor'
          ? `${{c.cpu_cores || 32}} Cores / ${{c.ram_gb || 128}} GB RAM`
          : `${{c.vcpu || 4}} vCPU / ${{c.vram_gb || 8}} GB RAM (${{c.vm_os || 'Linux'}})`;

        const k8sSpec = (c.node_type === 'k8s_control_plane' || c.node_type === 'k8s_worker' || c.k8s_cluster)
          ? `<div><strong style="color:#60a5fa">${{c.k8s_cluster || 'k8s-cluster'}}</strong> (${{c.k8s_cni || 'Cilium'}})</div>
             <div style="font-family:monospace; font-size:10.5px; color:var(--text-secondary);">Pod: ${{c.k8s_pod_cidr || '10.244.0.0/24'}} • Svc: ${{c.k8s_svc_cidr || '10.96.0.0/12'}}${{c.k8s_vip ? ' • VIP: ' + c.k8s_vip : ''}}</div>`
          : (c.node_type === 'hypervisor' ? `<span style="color:#fcd34d; font-size:11px;">${{c.hypervisor || 'Proxmox VE'}} • ${{c.vswitch || 'vmbr0'}}</span>` : '<span style="color:var(--text-secondary);">Standard VM Workload</span>');

        return `
          <tr>
            <td>
              <span style="background:${{badgeColor}}; color:#fff; font-size:9.5px; font-weight:800; padding:2px 6px; border-radius:4px; margin-right:6px;">${{badgeLabel}}</span>
              <strong>${{c.name}}</strong>
              ${{c.planned ? '<span class="planned-badge">PLANNED</span>' : ''}}
            </td>
            <td>${{hostHyp ? `<strong>${{hostHyp.name}}</strong> (${{hostHyp.vswitch || 'vmbr0'}})` : '<span style="color:#fcd34d;">Bare-Metal Host</span>'}}</td>
            <td>${{swDev ? `${{swDev.name}} • <strong>Port ${{swPortIdx}}</strong>` : 'Unassigned'}}</td>
            <td>
              <span class="vlan-badge" style="--vlan-color:${{vObj.color}}">VLAN ${{c.vlan_id}}</span>
              <span style="font-family:monospace; margin-left:6px;">${{c.ip}}</span>
            </td>
            <td>${{trunkStatusHtml}}</td>
            <td style="font-size:11.5px;">${{computeSpec}}</td>
            <td>${{k8sSpec}}</td>
            <td>
              <button class="btn-mini" onclick="removeNodeFromPlanner('${{c.id}}', 'client')">&times; Remove</button>
            </td>
          </tr>
        `;
      }}).join('');

      const bottleneckCount = TOPOLOGY.links.filter(l => l.is_bottleneck).length;
      const linkSpeedOptions = [
        {{ val: 100, label: '100 Mbps (FastE)' }},
        {{ val: 1000, label: '1 Gbps (GbE)' }},
        {{ val: 2500, label: '2.5 Gbps (2.5GbE)' }},
        {{ val: 5000, label: '5 Gbps (5GbE)' }},
        {{ val: 10000, label: '10 Gbps (SFP+ / 10GbE)' }},
        {{ val: 25000, label: '25 Gbps (SFP28)' }},
        {{ val: 40000, label: '40 Gbps (QSFP+)' }},
        {{ val: 100000, label: '100 Gbps (QSFP28)' }}
      ];
      const linkMediumOptions = [
        'Cat5e RJ45 (100BASE-TX)',
        'Cat6 RJ45 Copper (1000BASE-T)',
        'Cat6 PoE+ RJ45 (1000BASE-T)',
        'Cat6A RJ45 (2.5GBASE-T)',
        'Cat6A PoE+ RJ45 (2.5GBASE-T)',
        'Cat6A RJ45 (10GBASE-T)',
        'SFP+ DAC Twinax (10G)',
        'SFP+ Fiber Optics (10GBASE-SR/LR)',
        'SFP28 DAC / Fiber (25G)',
        'QSFP28 Fiber Trunk (100G)',
        'VirtIO vSwitch Bridge (vmbr0)',
        'WiFi 6E 6GHz (160MHz OFDMA)',
        'WiFi 6 5GHz (80MHz MIMO)',
        'WiFi 4 2.4GHz (20MHz IoT)'
      ];

      const linkBottleneckRowsHtml = TOPOLOGY.links.map(l => {{
        const util = Math.min(100, Math.round(l.utilization_pct || 0));
        const barColor = l.is_bottleneck ? (l.bottleneck_severity === 'critical' ? '#ef4444' : '#f59e0b') : '#10b981';
        const speedSelectHtml = `
          <select style="background:#0f172a; color:#f8fafc; border:1px solid var(--border); border-radius:4px; padding:3px 6px; font-size:11px;"
                  onchange="updateLinkSpeedOrMedium('${{l.id}}', 'speed', parseInt(this.value, 10))">
            ${{linkSpeedOptions.map(o => `<option value="${{o.val}}" ${{Number(l.speed) === o.val ? 'selected' : ''}}>${{o.label}}</option>`).join('')}}
            ${{!linkSpeedOptions.some(o => o.val === Number(l.speed)) ? `<option value="${{l.speed}}" selected>${{formatLinkSpeed(l.speed)}} (Custom/WiFi)</option>` : ''}}
          </select>
        `;
        const medSelectHtml = `
          <select style="background:#0f172a; color:#93c5fd; border:1px solid var(--border); border-radius:4px; padding:3px 6px; font-size:11px;"
                  onchange="updateLinkSpeedOrMedium('${{l.id}}', 'medium', this.value)">
            ${{linkMediumOptions.map(m => `<option value="${{m}}" ${{l.medium === m ? 'selected' : ''}}>${{m}}</option>`).join('')}}
            ${{!linkMediumOptions.includes(l.medium) ? `<option value="${{l.medium}}" selected>${{l.medium}}</option>` : ''}}
          </select>
        `;

        const isoCarried = l.isolated_vlans_carried || [];
        const truncVlans = l.truncated_vlans || [];
        const isoTruncHtml = `
          <div style="display:flex; flex-direction:column; gap:3px; font-size:11px;">
            ${{l.is_dedicated_isolated_line && l.dedicated_isolated_vlan
              ? `<span style="color:#fcd34d; font-weight:800;">&#x1F512; Dedicated Isolated Line (V${{l.dedicated_isolated_vlan}})</span>`
              : (isoCarried.length
                  ? `<span style="color:#fcd34d; font-weight:700;">&#x1F512; Parallel Iso Lines: V${{isoCarried.join(', V')}}</span>`
                  : `<span style="color:var(--text-muted);">No isolated VLANs carried</span>`)}}
            ${{truncVlans.length
              ? `<span style="color:#fb7185; font-weight:700;">&#x2702; Truncated: V${{truncVlans.join(', V')}}</span>`
              : `<span style="color:#34d399; font-size:10px;">No VLANs truncated</span>`}}
          </div>
        `;

        return `
          <tr style="${{l.is_bottleneck ? 'background:rgba(239, 68, 68, 0.06);' : ''}}">
            <td>
              <strong>${{l.source_name}}</strong> <span style="color:var(--text-secondary); font-size:11px;">(${{l.source_port ? 'P' + l.source_port : 'vSwitch/WiFi'}})</span>
              &rarr; <strong>${{l.target_name}}</strong>
            </td>
            <td>${{speedSelectHtml}}</td>
            <td>${{medSelectHtml}}</td>
            <td>
              <div style="display:flex; align-items:center; gap:6px;">
                <input type="number" value="${{Math.round(l.throughput_mbps || 0)}}" min="0" max="100000"
                       style="width:68px; background:#0f172a; color:#fff; border:1px solid var(--border); border-radius:4px; padding:2px 5px; font-size:11px;"
                       onchange="updateLinkSpeedOrMedium('${{l.id}}', 'throughput_mbps', parseFloat(this.value || '0'))" />
                <span style="font-size:11px; color:var(--text-secondary);">Mbps (${{util}}%)</span>
              </div>
              <div style="height:4px; width:125px; background:#1e293b; border-radius:2px; overflow:hidden; margin-top:4px;">
                <div style="width:${{Math.max(4, util)}}%; height:100%; background:${{barColor}};"></div>
              </div>
            </td>
            <td style="font-family:monospace; font-size:11.5px;">
              ${{l.oversubscription_ratio && l.oversubscription_ratio > 1.05
                ? `<strong style="color:#fbbf24">${{l.oversubscription_ratio}}:1</strong> (${{formatLinkSpeed(l.downstream_capacity_mbps)}} &rarr; ${{formatLinkSpeed(l.speed)}})`
                : `<span style="color:#10b981;">1:1 Non-Blocking</span>`}}
            </td>
            <td>${{isoTruncHtml}}</td>
            <td style="font-size:11.5px;">
              ${{l.is_bottleneck
                ? `<span style="color:${{l.bottleneck_severity === 'critical' ? '#f87171' : '#fbbf24'}}; font-weight:700;">
                     ${{l.bottleneck_severity === 'critical' ? '&#x26A0; CRITICAL BOTTLENECK:' : '&#x26A1; CHOKE / WARNING:'}}
                   </span> ${{l.bottleneck_reason}}`
                : `<span style="color:#34d399; font-weight:700;">&#x2714; Optimal</span> — ${{l.bottleneck_reason || 'Full line-rate'}}`}}
            </td>
            <td style="white-space:nowrap;">
              ${{l.is_bottleneck
                ? `<button class="btn-mini" style="border-color:#34d399; color:#34d399; font-weight:700;" onclick="autoUpgradeBottleneckedLink('${{l.id}}')">
                     &#x26A1; Auto-Upgrade to 10G SFP+
                   </button>`
                : `<span style="color:var(--text-muted); font-size:11px;">No action needed</span>`}}
            </td>
          </tr>
        `;
      }}).join('');

      const ipamRowsHtml = TOPOLOGY.vlans.map(v => {{
        const layer = TOPOLOGY.vlan_layers[v.vlan_id] || {{}};
        const allocatedIps = [
          ...TOPOLOGY.devices.filter(d => (d.ip || '').startsWith(v.subnet.split('.').slice(0, 3).join('.'))).map(d => `${{d.ip}} (${{d.name}})`),
          ...TOPOLOGY.clients.filter(c => c.vlan_id === v.vlan_id).map(c => `${{c.ip}} (${{c.name}})`)
        ];
        return `
          <tr>
            <td>
              <span class="vlan-badge" style="--vlan-color:${{v.color}}">VLAN ${{v.vlan_id}}</span>
              ${{v.planned ? '<span class="planned-badge">PLANNED</span>' : ''}}
            </td>
            <td><strong>${{v.name}}</strong></td>
            <td style="font-family:monospace;">${{v.subnet}}</td>
            <td style="font-family:monospace; color:var(--text-secondary);">${{v.dhcp_range || 'Auto'}}</td>
            <td>${{v.domain_name || '—'}}</td>
            <td>
              ${{v.isolated
                ? `<span style="color:#f59e0b; font-weight:800;">&#x1F512; Fully Isolated (Dedicated Line)</span>`
                : `<span style="color:#10b981;">Routed Corporate</span>`}}
              <button class="btn-mini" style="margin-left:6px; font-size:10px; padding:1px 6px;" onclick="toggleVlanIsolation(${{v.vlan_id}})" title="Toggle L3 Isolation &amp; Dedicated Line rendering">
                ${{v.isolated ? 'Set Routed' : 'Set Isolated'}}
              </button>
            </td>
            <td>
              <span style="color:#34d399">${{layer.native_port_count || 0}} Native</span> &bull;
              <span style="color:#60a5fa">${{layer.tagged_port_count || 0}} Tagged</span> &bull;
              <span style="color:#fb7185">${{layer.blocked_port_count || 0}} Truncated/Blocked</span>
            </td>
            <td style="font-size:11px; color:var(--text-secondary);">
              ${{allocatedIps.length ? allocatedIps.join(', ') : 'No static/client IPs assigned yet'}}
            </td>
            <td style="white-space:nowrap;">
              <button class="btn-mini" style="border-color:#fb7185; color:#fda4af; margin-right:4px;" onclick="truncateVlanOnUnusedTrunks(${{v.vlan_id}})" title="Truncate (prune) VLAN ${{v.vlan_id}} on all trunks where no downstream device/client utilizes it">
                &#x2702; Truncate Unused Trunks
              </button>
              <button class="btn-mini" onclick="deletePlannedVlan(${{v.vlan_id}})" title="Remove VLAN from plan">&times; Remove</button>
            </td>
          </tr>
        `;
      }}).join('');

      const activeDev = TOPOLOGY.devices.find(d => d.mac === selectedNodeId) || TOPOLOGY.devices[0];
      let portPlannerRowsHtml = '';
      if (activeDev) {{
        const firstIsoVlan = (TOPOLOGY.vlans.find(v => v.isolated) || {{ vlan_id: 30 }}).vlan_id;
        portPlannerRowsHtml = activeDev.ports.map(pt => {{
          const cycleButtons = TOPOLOGY.vlans.map(v => {{
            let stateClass = 'state-blocked';
            let stateLabel = 'TRUNC/BLOCKED';
            if (pt.native_vlan === v.vlan_id) {{
              stateClass = 'state-native';
              stateLabel = 'NATIVE';
            }} else if ((pt.tagged_vlans || []).includes(v.vlan_id)) {{
              stateClass = 'state-tagged';
              stateLabel = 'TAGGED';
            }}
            return `
              <span class="vlan-cycle-btn ${{stateClass}}"
                    onclick="cyclePortVlanState('${{activeDev.mac}}', ${{pt.port_idx}}, ${{v.vlan_id}})"
                    title="Click to cycle VLAN ${{v.vlan_id}} (${{v.name}}): Native → Tagged → Truncated/Blocked">
                ${{v.isolated ? '&#x1F512;' : ''}}V${{v.vlan_id}}: ${{stateLabel}}
              </span>
            `;
          }}).join('');

          return `
            <tr>
              <td><strong>Port ${{pt.port_idx}}</strong></td>
              <td>${{pt.name}}</td>
              <td>
                <div class="port-vlan-tagger">${{cycleButtons}}</div>
              </td>
              <td style="white-space:nowrap;">
                <button class="btn-mini" onclick="setPortQuickPreset('${{activeDev.mac}}', ${{pt.port_idx}}, 'full_trunk')">Full Trunk</button>
                <button class="btn-mini" style="border-color:#fb7185; color:#fda4af;" onclick="setPortQuickPreset('${{activeDev.mac}}', ${{pt.port_idx}}, 'truncate_isolated')">&#x2702; Truncate Isolated</button>
                <button class="btn-mini" style="border-color:#f59e0b; color:#fcd34d;" onclick="setPortQuickPreset('${{activeDev.mac}}', ${{pt.port_idx}}, 'dedicated_isolated', ${{pt.native_vlan && TOPOLOGY.vlans.some(v => v.vlan_id === pt.native_vlan && v.isolated) ? pt.native_vlan : firstIsoVlan}})">&#x1F512; Dedicated Isolated Line</button>
                <button class="btn-mini" onclick="setPortQuickPreset('${{activeDev.mac}}', ${{pt.port_idx}}, 'access_only', ${{pt.native_vlan || 1}})">Access Only</button>
              </td>
            </tr>
          `;
        }}).join('');
      }}

      const wan = ensureWanConfig();
      const activeWanIsp = getActiveWanIsp();
      const inFailover = isFailoverModeActive();

      const ispRowsHtml = (wan.isps || []).map(isp => {{
        const isActiveWan = activeWanIsp && activeWanIsp.id === isp.id;
        const isPrimaryFailed = inFailover && isp.role === 'primary';
        const vlanChips = TOPOLOGY.vlans.map(v => {{
          const allowed = (isp.allowed_vlans || []).includes(v.vlan_id);
          return `
            <span class="vlan-cycle-btn ${{allowed ? 'state-native' : 'state-blocked'}}"
                  onclick="toggleIspAllowedVlan('${{isp.id}}', ${{v.vlan_id}})"
                  title="Click to toggle whether VLAN ${{v.vlan_id}} (${{v.name}}) gets Internet access when routed over ${{isp.wan_id}}">
              ${{allowed ? '🌐' : '🚫'}} V${{v.vlan_id}}
            </span>
          `;
        }}).join('');

        const tiersKey = (isp.allowed_device_tiers || []).slice().sort().join(',');
        let tierPresetVal = 'critical_standard';
        if (tiersKey === 'critical') tierPresetVal = 'critical_only';
        else if ((isp.allowed_device_tiers || []).includes('restricted')) tierPresetVal = 'all_tiers';

        const allowedCount = TOPOLOGY.clients.filter(c => doesEntityGetInternetInFailover(c, false, isp)).length;

        return `
          <tr style="${{isActiveWan ? 'background:rgba(16, 185, 129, 0.08);' : ''}}">
            <td>
              <span style="background:${{isPrimaryFailed ? '#dc2626' : (isActiveWan ? '#059669' : '#d97706')}}; color:#fff; font-size:10px; font-weight:800; padding:2px 7px; border-radius:4px; margin-right:6px;">
                ${{isp.wan_id}} (Tier ${{isp.priority}})
              </span>
              <strong>${{isp.name}}</strong>
              ${{isp.metered ? '<span style="background:rgba(244,63,94,0.2); border:1px solid #fb7185; color:#fda4af; font-size:9.5px; padding:1px 5px; border-radius:4px; margin-left:5px; font-weight:700;">METERED / QUOTA</span>' : ''}}
            </td>
            <td>Port ${{isp.gateway_port || '?'}} &bull; <span style="color:#93c5fd">${{isp.medium || 'Ethernet'}}</span></td>
            <td style="font-family:monospace; font-weight:700;">
              ${{formatLinkSpeed(isp.speed_down_mbps)}} &darr; / ${{formatLinkSpeed(isp.speed_up_mbps)}} &uarr;
              <div style="font-size:10px; color:var(--text-secondary); font-weight:400;">IP: ${{isp.public_ip || 'DHCP'}} &bull; ${{isp.latency_ms || 12}}ms</div>
            </td>
            <td style="font-size:11px;">
              <div><strong>${{isp.failover_policy || 'Failover Tier'}}</strong></div>
              <div style="color:var(--text-secondary); font-size:10px;">SLA Trigger: &gt;${{isp.sla_latency_threshold_ms || 100}}ms or &gt;${{isp.sla_packet_loss_pct || 5}}% loss</div>
            </td>
            <td>
              <div class="port-vlan-tagger">${{vlanChips}}</div>
            </td>
            <td>
              <select style="background:#0f172a; color:#f8fafc; border:1px solid var(--border); border-radius:4px; padding:4px 6px; font-size:11px;"
                      onchange="updateIspDeviceTierPolicy('${{isp.id}}', this.value)">
                <option value="all_tiers" ${{tierPresetVal === 'all_tiers' ? 'selected' : ''}}>All Devices (Critical + Standard + Restricted)</option>
                <option value="critical_standard" ${{tierPresetVal === 'critical_standard' ? 'selected' : ''}}>Critical + Standard Only (Block Restricted)</option>
                <option value="critical_only" ${{tierPresetVal === 'critical_only' ? 'selected' : ''}}>Critical Infrastructure &amp; Essential Hosts Only</option>
              </select>
              <div style="font-size:10px; color:var(--text-secondary); margin-top:3px;">
                <strong>${{allowedCount}} / ${{TOPOLOGY.clients.length}}</strong> hosts get Internet on ${{isp.wan_id}}
              </div>
            </td>
            <td style="white-space:nowrap;">
              ${{isp.role === 'primary'
                ? `<button class="btn-mini" style="border-color:#10b981; color:#34d399; font-weight:800;" onclick="setSimulatedFailoverState('normal')">
                     ${{!inFailover ? '🟢 Active Primary' : 'Restore WAN1 Primary'}}
                   </button>`
                : `<button class="btn-mini" style="border-color:${{isActiveWan ? '#ef4444' : '#f59e0b'}}; color:${{isActiveWan ? '#fca5a5' : '#fcd34d'}}; font-weight:800;"
                           onclick="setSimulatedFailoverState('${{isActiveWan ? 'normal' : isp.id}}')">
                     ${{isActiveWan ? '🚨 Failover Active (Click to Restore)' : '🚨 Simulate Failover'}}
                   </button>`}}
              <button class="btn-mini" style="margin-left:4px;" onclick="openIspEditModal('${{isp.id}}')" title="Configure ISP details, speeds, IP, and SLA thresholds">&#x270F;&#xFE0F; Edit</button>
              ${{wan.isps.length > 1 ? `<button class="btn-mini" style="margin-left:4px;" onclick="removePlannedIsp('${{isp.id}}')">&times;</button>` : ''}}
            </td>
          </tr>
        `;
      }}).join('');

      const ispHeadersForAccessMatrix = (wan.isps || []).map(isp => {{
        const isCurrent = activeWanIsp && activeWanIsp.id === isp.id;
        return `
          <th style="text-align:center; border-bottom:3px solid ${{isCurrent ? '#10b981' : '#f59e0b'}};">
            ${{isp.wan_id}}: ${{isp.name.split(' ')[0]}}<br/>
            <span style="font-size:9px; font-weight:400; color:${{isCurrent ? '#6ee7b7' : '#cbd5e1'}};">
              ${{isCurrent ? '● ACTIVE WAN' : (isp.metered ? 'Metered Failover' : 'Backup Failover')}}
            </span>
          </th>
        `;
      }}).join('');

      const allEntitiesForFailover = [
        ...TOPOLOGY.devices.map(d => ({{ entity: d, isDevice: true, id: d.mac, label: d.name, roleLabel: d.role.toUpperCase(), ip: d.ip, vlanId: 1 }})),
        ...TOPOLOGY.clients.map(c => ({{ entity: c, isDevice: false, id: c.id, label: c.name, roleLabel: (c.node_type || 'endpoint').toUpperCase(), ip: c.ip, vlanId: c.vlan_id }}))
      ];

      const failoverAccessRowsHtml = allEntitiesForFailover.map(item => {{
        const e = item.entity;
        const vObj = getVlanById(item.vlanId);
        const curTier = e.failover_tier || (item.isDevice ? 'critical' : 'standard');
        const activeAllowed = doesEntityGetInternetInFailover(e, item.isDevice, activeWanIsp);

        const perIspCells = (wan.isps || []).map(isp => {{
          const ok = doesEntityGetInternetInFailover(e, item.isDevice, isp);
          const vlanOk = item.isDevice || (isp.allowed_vlans || []).includes(item.vlanId);
          const tierOk = (isp.allowed_device_tiers || []).includes(curTier);
          let reason = 'Allowed Internet Access';
          if (!ok) {{
            if (!vlanOk && !tierOk) reason = `Blocked: VLAN ${{item.vlanId}} & Tier '${{curTier}}' both blocked on ${{isp.wan_id}}`;
            else if (!vlanOk) reason = `Blocked: VLAN ${{item.vlanId}} (${{vObj.name}}) is blocked on ${{isp.wan_id}}`;
            else reason = `Blocked: Device tier '${{curTier}}' is blocked on ${{isp.wan_id}}`;
          }}
          return `
            <td style="text-align:center;" title="${{reason}}">
              <span class="cell-badge ${{ok ? 'cell-native' : 'cell-blocked'}}">
                ${{ok ? '🌐 ALLOWED' : '🚫 CUT OFF'}}
              </span>
            </td>
          `;
        }}).join('');

        return `
          <tr style="${{!activeAllowed && inFailover ? 'background:rgba(239, 68, 68, 0.08);' : ''}}">
            <td>
              <span style="background:${{item.isDevice ? '#3b82f6' : '#64748b'}}; color:#fff; font-size:9px; font-weight:800; padding:2px 5px; border-radius:4px; margin-right:5px;">
                ${{item.roleLabel}}
              </span>
              <strong>${{item.label}}</strong>
            </td>
            <td>
              ${{item.isDevice
                ? `<span style="color:#93c5fd; font-family:monospace;">Mgmt (${{item.ip}})</span>`
                : `<span class="vlan-badge" style="--vlan-color:${{vObj.color}}">VLAN ${{item.vlanId}}</span> <span style="font-family:monospace; margin-left:4px;">${{item.ip}}</span>`}}
            </td>
            <td>
              <select style="background:#0f172a; color:#f8fafc; border:1px solid var(--border); border-radius:4px; padding:3px 6px; font-size:11px;"
                      onchange="updateEntityFailoverTier('${{item.id}}', ${{item.isDevice}}, this.value)">
                <option value="critical" ${{curTier === 'critical' ? 'selected' : ''}}>🟢 Critical — Always Allowed in All Failovers (incl. LTE/Sat)</option>
                <option value="standard" ${{curTier === 'standard' ? 'selected' : ''}}>🟡 Standard — Allowed on Broadband Backup (WAN2); Cut Off on Metered</option>
                <option value="restricted" ${{curTier === 'restricted' ? 'selected' : ''}}>🔴 Restricted — Cut Off from Internet in Any Failover (Local LAN Only)</option>
              </select>
            </td>
            <td>
              <span class="cell-badge ${{activeAllowed ? 'cell-native' : 'cell-blocked'}}" style="font-size:10.5px;">
                ${{activeAllowed ? '🌐 INTERNET ACTIVE (' + (activeWanIsp ? activeWanIsp.wan_id : 'WAN1') + ')' : '🚫 NO INTERNET IN CURRENT FAILOVER'}}
              </span>
            </td>
            ${{perIspCells}}
          </tr>
        `;
      }}).join('');

      container.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:18px;">
          <div>
            <h2 style="font-size:18px; font-weight:800;">&#x1F4D0; Network Pre-Planning Studio: Visual Topology Planner, Multi-ISP Failover, Pre-VLANning &amp; IPAM</h2>
            <p style="font-size:12px; color:var(--text-secondary); margin-top:2px;">
              Drop &amp; arrange planned hardware &amp; ISP WAN blocks (up to ${{wan.max_supported_isps}} Max ISPs), simulate WAN failover policies, and control which devices get Internet access during failover.
            </p>
          </div>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <button class="btn-auth" onclick="exportVlansJson()">&#x2B07; Export VLANs JSON</button>
            <button class="btn-auth" onclick="triggerImportVlans()">&#x2B06; Import VLANs JSON</button>
            <button class="btn-auth btn-apikey" onclick="exportPlannedBlueprintJson()">&#x1F4BE; Export Planned Blueprint JSON</button>
            <button class="btn-auth btn-login" onclick="switchView('topology')">&#x1F5FA; View on Main Topology Map</button>
          </div>
        </div>

        <!-- Interactive Visual Topology-Based Planner Canvas -->
        <div class="topo-planner-card">
          <div class="topo-planner-toolbar">
            <div class="palette-group">
              <span style="font-size:11px; font-weight:700; color:var(--text-secondary); text-transform:uppercase; margin-right:4px;">Drop Hardware:</span>
              <button class="palette-btn" style="border-color:#10b981;" onclick="quickDropPlannedIsp()">
                <span style="color:#10b981;">&#x1F310;</span> + ISP (${{wan.isps.length}}/${{wan.max_supported_isps}})
              </button>
              <span style="display:inline-flex; gap:3px; align-items:center;">
                <select id="drop-gw-model" style="background:var(--bg-primary); color:var(--text-primary); border:1px solid #8b5cf6; border-radius:5px; padding:4px 6px; font-size:11px;">
                  ${{buildCatalogOptionsHtml('gateway')}}
                </select>
                <button class="palette-btn" style="border-color:#8b5cf6;" onclick="quickDropCatalogHardware('drop-gw-model')">+ Router</button>
              </span>
              <span style="display:inline-flex; gap:3px; align-items:center;">
                <select id="drop-sw-model" style="background:var(--bg-primary); color:var(--text-primary); border:1px solid #3b82f6; border-radius:5px; padding:4px 6px; font-size:11px;">
                  ${{buildCatalogOptionsHtml('switch')}}
                </select>
                <button class="palette-btn" style="border-color:#3b82f6;" onclick="quickDropCatalogHardware('drop-sw-model')">+ Switch</button>
              </span>
              <span style="display:inline-flex; gap:3px; align-items:center;">
                <select id="drop-ap-model" style="background:var(--bg-primary); color:var(--text-primary); border:1px solid #10b981; border-radius:5px; padding:4px 6px; font-size:11px;">
                  ${{buildCatalogOptionsHtml('ap')}}
                </select>
                <button class="palette-btn" style="border-color:#10b981;" onclick="quickDropCatalogHardware('drop-ap-model')">+ AP</button>
              </span>
              <span style="display:inline-flex; gap:3px; align-items:center;">
                <select id="drop-misc-model" style="background:var(--bg-primary); color:var(--text-primary); border:1px solid #f59e0b; border-radius:5px; padding:4px 6px; font-size:11px;">
                  ${{buildCatalogOptionsHtml('misc')}}
                </select>
                <button class="palette-btn" style="border-color:#f59e0b;" onclick="quickDropCatalogHardware('drop-misc-model')">+ Misc</button>
              </span>
              <button class="palette-btn" onclick="quickDropPlannedClient()">
                <span style="color:#fbbf24;">&#x25C6;</span> + Host
              </button>
              <button class="palette-btn" onclick="quickDropPlannedVmOrK8s('hypervisor')">
                <span style="color:#f59e0b;">&#x25A3;</span> + Hypervisor
              </button>
              <button class="palette-btn" onclick="quickDropPlannedVmOrK8s('vm')">
                <span style="color:#a855f7;">&#x25C8;</span> + VM
              </button>
              <button class="palette-btn" onclick="quickDropPlannedVmOrK8s('k8s_control_plane')">
                <span style="color:#3b82f6;">&#x2638;</span> + K8s CP
              </button>
              <button class="palette-btn" onclick="quickDropPlannedVmOrK8s('k8s_worker')">
                <span style="color:#06b6d4;">&#x2638;</span> + K8s Worker
              </button>
            </div>
            <div class="palette-group">
              <button class="palette-btn ${{plannerCableMode ? 'active-mode' : ''}}" id="btn-cable-mode" onclick="togglePlannerCableMode()">
                &#x1F517; ${{plannerCableMode ? (plannerCableSource ? 'Click Target Node to Connect… (Cancel)' : 'Click Source Node to Start Cable… (Cancel)') : 'Connect Uplink / Cable Tool'}}
              </button>
              <button class="palette-btn" onclick="autoLayoutTopologyPlanner()">
                &#x2728; Auto-Arrange Hierarchy
              </button>
              <button class="palette-btn" onclick="centerPlannerCamera()">
                &#x1F3AF; Center View
              </button>
            </div>
          </div>

          <div class="topo-planner-workspace">
            <svg id="planner-topology-svg" class="${{plannerCableMode ? 'cable-cursor' : ''}}" xmlns="http://www.w3.org/2000/svg">
              <g id="planner-vp-group">
                <g id="planner-links-layer"></g>
                <g id="planner-link-pills-layer"></g>
                <g id="planner-nodes-layer"></g>
              </g>
            </svg>
            <div class="planner-side-editor" id="planner-side-editor"></div>
          </div>
        </div>

        <div class="planner-grid" style="grid-template-columns: repeat(2, 1fr);">
          <!-- Card 1: Pre-VLANning & Subnet Calculator -->
          <div class="planner-card">
            <div class="planner-card-header">
              <h3>1. Pre-Plan New VLAN &amp; Subnet (IPAM)</h3>
              <span style="font-size:11px; color:#60a5fa;">Auto-calculates 10.10.X.1/24</span>
            </div>
            <div class="planner-card-body">
              <div class="planner-form-row">
                <div class="planner-input-group">
                  <label>VLAN ID (802.1Q Tag)</label>
                  <input type="number" id="plan-vlan-id" placeholder="50" value="50" min="1" max="4094" oninput="autoFillSubnetFromVlanId()" />
                </div>
                <div class="planner-input-group">
                  <label>VLAN Name / Purpose</label>
                  <input type="text" id="plan-vlan-name" placeholder="VoIP &amp; Conferencing" value="VoIP &amp; Conferencing" />
                </div>
                <div class="planner-input-group">
                  <label>Gateway / CIDR Subnet</label>
                  <input type="text" id="plan-vlan-subnet" placeholder="10.10.50.1/24" value="10.10.50.1/24" />
                </div>
              </div>
              <div class="planner-form-row">
                <div class="planner-input-group">
                  <label>Pre-Planned DHCP Pool</label>
                  <input type="text" id="plan-vlan-dhcp" placeholder="10.10.50.50 - 10.10.50.250" value="10.10.50.50 - 10.10.50.250" />
                </div>
                <div class="planner-input-group">
                  <label>DNS Suffix / Domain</label>
                  <input type="text" id="plan-vlan-domain" placeholder="voip.lan" value="voip.lan" />
                </div>
                <div class="planner-input-group">
                  <label>L3 Isolation</label>
                  <select id="plan-vlan-isolated">
                    <option value="false">Standard Corporate (Routed)</option>
                    <option value="true">Isolated / Guest / IoT ACL</option>
                  </select>
                </div>
              </div>
              <div class="planner-form-row">
                <div class="planner-input-group">
                  <label>Default Switch Port Pre-VLANning Policy</label>
                  <select id="plan-vlan-port-policy">
                    <option value="trunk_tagged">Allow Tagged on Existing Trunks (Block on Access Ports)</option>
                    <option value="block_all">Zero-Trust: Block on All Ports Until Explicitly Allowed</option>
                  </select>
                </div>
                <div>
                  <button class="btn-auth btn-login" style="width:100%; justify-content:center;" onclick="addPlannedVlan()">
                    + Add Pre-Planned VLAN Layer
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- Card 2: Pre-Plan Infrastructure Hardware (Switches, Gateways, APs) -->
          <div class="planner-card">
            <div class="planner-card-header">
              <h3>2. Pre-Plan Infrastructure Device &amp; Uplink</h3>
              <span style="font-size:11px; color:#34d399;">Adds draggable block to topology</span>
            </div>
            <div class="planner-card-body">
              <div class="planner-form-row">
                <div class="planner-input-group">
                  <label>Device Hostname</label>
                  <input type="text" id="plan-dev-name" placeholder="USW-Pro-Max-16-Lab" value="USW-Pro-Max-16-Lab" />
                </div>
                <div class="planner-input-group">
                  <label>Role</label>
                  <select id="plan-dev-role">
                    <option value="switch">Switch (USW)</option>
                    <option value="ap">Access Point (UAP)</option>
                    <option value="gateway">Gateway (UDM / UXG)</option>
                  </select>
                </div>
                <div class="planner-input-group">
                  <label>UniFi Model</label>
                  <input type="text" id="plan-dev-model" placeholder="USW-Pro-Max-16" value="USW-Pro-Max-16" />
                </div>
              </div>
              <div class="planner-form-row">
                <div class="planner-input-group">
                  <label>Pre-Allocated Mgmt IP</label>
                  <input type="text" id="plan-dev-ip" placeholder="192.168.1.15" value="192.168.1.15" />
                </div>
                <div class="planner-input-group">
                  <label>Port Count</label>
                  <input type="number" id="plan-dev-ports" value="16" min="1" max="48" />
                </div>
                <div class="planner-input-group">
                  <label>Default Native VLAN</label>
                  <select id="plan-dev-native-vlan">${{vlanOptionsHtml}}</select>
                </div>
              </div>
              <div class="planner-form-row">
                <div class="planner-input-group">
                  <label>Uplink Parent Switch / Gateway</label>
                  <select id="plan-dev-uplink-dev">${{deviceOptionsHtml}}</select>
                </div>
                <div class="planner-input-group">
                  <label>Parent Uplink Port #</label>
                  <input type="number" id="plan-dev-uplink-port" value="10" min="1" max="52" />
                </div>
                <div>
                  <button class="btn-auth btn-apikey" style="width:100%; justify-content:center;" onclick="addPlannedInfrastructureDevice()">
                    + Add Planned Device
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- Card 3 & Card 4 moved to full-page K8s, Hypervisors & Endpoints tab -->
          <!-- Card 5: Pre-Plan Multi-WAN ISP Uplink & Failover Policy (Max Supported ISPs: 8) -->
          <div class="planner-card" style="grid-column: span 2; border-color:#10b981;">
            <div class="planner-card-header" style="background:rgba(16, 185, 129, 0.14);">
              <h3>5. Pre-Plan Multi-WAN ISP Uplink &amp; Failover Policy (Configured: ${{wan.isps.length}} / ${{wan.max_supported_isps}} Max Supported ISPs)</h3>
              <div style="display:flex; align-items:center; gap:8px;">
                <span style="font-size:11px; color:#6ee7b7;">Gateway Hardware Max Supported ISPs:</span>
                <select style="background:#0f172a; color:#34d399; border:1px solid #10b981; border-radius:4px; padding:2px 6px; font-size:11px; font-weight:700;"
                        onchange="updateMaxSupportedIsps(parseInt(this.value, 10))">
                  <option value="2" ${{wan.max_supported_isps === 2 ? 'selected' : ''}}>2 ISPs (Dual-WAN Standard UDM)</option>
                  <option value="4" ${{wan.max_supported_isps === 4 ? 'selected' : ''}}>4 ISPs (Quad-WAN + U-LTE-Pro)</option>
                  <option value="6" ${{wan.max_supported_isps === 6 ? 'selected' : ''}}>6 ISPs (Enterprise Multi-WAN)</option>
                  <option value="8" ${{wan.max_supported_isps === 8 ? 'selected' : ''}}>8 ISPs (Max Supported Multi-WAN + SD-WAN)</option>
                </select>
              </div>
            </div>
            <div class="planner-card-body">
              <div class="planner-form-row">
                <div class="planner-input-group">
                  <label>ISP / Carrier Name</label>
                  <input type="text" id="plan-isp-name" placeholder="Verizon Business 5G / Fiber" value="Verizon Business 5G Fixed Wireless" />
                </div>
                <div class="planner-input-group">
                  <label>WAN Slot &amp; Gateway Port #</label>
                  <div style="display:flex; gap:6px;">
                    <input type="text" id="plan-isp-wanid" value="WAN${{Math.min(wan.max_supported_isps, wan.isps.length + 1)}}" style="width:78px;" />
                    <input type="number" id="plan-isp-port" value="${{8 + wan.isps.length}}" min="1" max="52" style="flex:1;" title="Gateway WAN Port #" />
                  </div>
                </div>
                <div class="planner-input-group">
                  <label>Speed Down / Up (Mbps) &amp; Medium</label>
                  <div style="display:flex; gap:6px;">
                    <input type="number" id="plan-isp-down" value="500" min="1" max="100000" style="width:70px;" title="Download Mbps" />
                    <input type="number" id="plan-isp-up" value="100" min="1" max="100000" style="width:65px;" title="Upload Mbps" />
                    <input type="text" id="plan-isp-med" value="5G Sub-6 / C-Band RJ45" style="flex:1;" placeholder="Physical Medium" />
                  </div>
                </div>
                <div class="planner-input-group">
                  <label>Failover Role &amp; Allowed Device Access Tier</label>
                  <div style="display:flex; gap:6px;">
                    <select id="plan-isp-tierpolicy" style="flex:1;">
                      <option value="critical_only">Failover: Critical Devices Only (Metered/LTE/Sat)</option>
                      <option value="critical_standard" selected>Failover: Critical + Standard Devices (Block Restricted)</option>
                      <option value="all_tiers">Active/Load-Balanced: All Devices Allowed</option>
                    </select>
                    <button class="btn-auth btn-login" style="white-space:nowrap;" onclick="addPlannedIspFromForm()">
                      + Add ISP Uplink (${{wan.isps.length}}/${{wan.max_supported_isps}})
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Section 3.1: Multi-ISP WAN Uplinks & Failover Policies Schedule -->
        <div class="matrix-device-card" style="border-color:rgba(16, 185, 129, 0.5);">
          <div class="matrix-device-header" style="background:rgba(6, 78, 59, 0.25);">
            <div>
              <strong style="font-size:15px;">&#x1F310; Multi-ISP WAN Uplinks &amp; Failover Policy Schedule (${{wan.isps.length}} Configured / ${{wan.max_supported_isps}} Max Supported ISPs)</strong>
              <span style="color:var(--text-secondary); font-size:12px; margin-left:10px;">
                Configure SLA Failover Triggers, Allowed VLANs per ISP, and Allowed Device Tiers During Outages
              </span>
            </div>
            <div style="display:flex; gap:8px; align-items:center;">
              <span style="font-size:11.5px; color:${{inFailover ? '#fca5a5' : '#6ee7b7'}}; font-weight:800;">
                ${{inFailover ? '🚨 SIMULATING FAILOVER ON ' + (activeWanIsp ? activeWanIsp.wan_id : '') : '🟢 NORMAL OPERATION (WAN1 PRIMARY)'}}
              </span>
              ${{inFailover ? `<button class="btn-mini" style="border-color:#10b981; color:#34d399; font-weight:800;" onclick="setSimulatedFailoverState('normal')">Restore Normal WAN1</button>` : ''}}
            </div>
          </div>
          <div style="overflow-x:auto;">
            <table class="port-matrix">
              <thead>
                <tr>
                  <th>ISP / WAN Slot &amp; Priority</th>
                  <th>Gateway Port &amp; Medium</th>
                  <th>Bandwidth &amp; Public IP</th>
                  <th>Failover Policy &amp; SLA Trigger</th>
                  <th>Allowed VLANs on ISP (Click to Toggle Failover Access)</th>
                  <th>Allowed Device Tiers in Failover</th>
                  <th>Simulate / Action</th>
                </tr>
              </thead>
              <tbody>
                ${{ispRowsHtml}}
              </tbody>
            </table>
          </div>
        </div>

        <!-- Section 3.15: What Devices & Clients Get Internet Access When in Failover -->
        <div class="matrix-device-card" style="border-color:rgba(245, 158, 11, 0.5);">
          <div class="matrix-device-header" style="background:rgba(120, 53, 15, 0.24);">
            <div>
              <strong style="font-size:15px;">&#x1F6E1; Failover Internet Access Policy Matrix — What Devices Get Internet Access in Failover (${{allEntitiesForFailover.length}} Nodes)</strong>
              <span style="color:var(--text-secondary); font-size:12px; margin-left:10px;">
                Assign each device/host to Critical, Standard, or Restricted tier to control exactly who keeps Internet access across WAN1..WAN${{wan.isps.length}}
              </span>
            </div>
          </div>
          <div style="overflow-x:auto;">
            <table class="port-matrix">
              <thead>
                <tr>
                  <th>Device / Host / VM / K8s Node</th>
                  <th>VLAN &amp; IPv4</th>
                  <th>Assigned Failover Internet Access Tier</th>
                  <th>Current Live Internet Status (${{activeWanIsp ? activeWanIsp.wan_id : 'WAN1'}})</th>
                  ${{ispHeadersForAccessMatrix}}
                </tr>
              </thead>
              <tbody>
                ${{failoverAccessRowsHtml}}
              </tbody>
            </table>
          </div>
        </div>

        <!-- Section 3.2: Link Speed, Physical/Virtual Medium & Throughput Bottleneck Analyzer -->
        <div class="matrix-device-card" style="border-color:${{bottleneckCount > 0 ? 'rgba(245, 158, 11, 0.55)' : 'rgba(16, 185, 129, 0.45)'}};">
          <div class="matrix-device-header" style="background:${{bottleneckCount > 0 ? 'rgba(120, 53, 15, 0.25)' : 'rgba(6, 78, 59, 0.22)'}};">
            <div>
              <strong style="font-size:15px;">&#x26A1; Link Speed, Physical/Virtual Medium &amp; Throughput Bottleneck Analyzer (${{TOPOLOGY.links.length}} Connections &bull; <span style="color:${{bottleneckCount > 0 ? '#fbbf24' : '#34d399'}}">${{bottleneckCount}} Bottlenecks Detected</span>)</strong>
              <span style="color:var(--text-secondary); font-size:12px; margin-left:10px;">
                Inspect &amp; modify link speeds, cable/wireless/vSwitch media, throughput utilization, and uplink oversubscription ratios
              </span>
            </div>
            <div>
              ${{bottleneckCount > 0 ? `<button class="btn-mini" style="border-color:#34d399; color:#34d399; font-weight:800;" onclick="autoUpgradeAllBottlenecks()">&#x26A1; Auto-Upgrade All (${{bottleneckCount}}) Bottlenecked Links</button>` : ''}}
            </div>
          </div>
          <div style="overflow-x:auto;">
            <table class="port-matrix">
              <thead>
                <tr>
                  <th>Connection (Source &rarr; Target)</th>
                  <th>Negotiated / Planned Link Speed</th>
                  <th>Physical / Virtual Link Medium</th>
                  <th>Throughput &amp; Link Utilization</th>
                  <th>Downstream Oversubscription</th>
                  <th>&#x1F512; Dedicated Isolated Lines &amp; &#x2702; Truncation</th>
                  <th>Throughput Bottleneck Diagnosis</th>
                  <th>Remediation</th>
                </tr>
              </thead>
              <tbody>
                ${{linkBottleneckRowsHtml}}
              </tbody>
            </table>
          </div>
        </div>

        <!-- Section 4: IPAM & Pre-VLANning Master Schedule Table -->
        <div class="matrix-device-card">
          <div class="matrix-device-header">
            <div>
              <strong style="font-size:15px;">IPAM &amp; VLAN Addressing Schedule (${{TOPOLOGY.vlans.length}} VLANs)</strong>
              <span style="color:var(--text-secondary); font-size:12px; margin-left:10px;">Live &amp; Pre-Planned Subnets, Gateways, DHCP Pools, Isolated Dedicated Lines, and Trunk Truncation</span>
            </div>
            <div>
              <button class="btn-mini" style="border-color:#fb7185; color:#fda4af; font-weight:800;" onclick="autoTruncateAllIsolatedVlans()">
                &#x2702; Auto-Truncate All Isolated VLANs on Unused Trunks
              </button>
            </div>
          </div>
          <div style="overflow-x:auto;">
            <table class="port-matrix">
              <thead>
                <tr>
                  <th>VLAN Tag</th>
                  <th>Name</th>
                  <th>Gateway / CIDR</th>
                  <th>DHCP Pool</th>
                  <th>Domain</th>
                  <th>Security</th>
                  <th>Port Distribution</th>
                  <th>Allocated / Pre-Addressed IPs</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                ${{ipamRowsHtml}}
              </tbody>
            </table>
          </div>
        </div>

        <!-- Section 5: Interactive Per-Port Pre-VLANning & Block Assignment -->
        <div class="matrix-device-card">
          <div class="matrix-device-header">
            <div style="display:flex; align-items:center; gap:12px;">
              <strong style="font-size:15px;">Interactive Per-Port Pre-VLANning Designer:</strong>
              <select style="background:var(--bg-primary); color:#fff; border:1px solid var(--border); padding:6px 10px; border-radius:6px; font-size:13px;"
                      onchange="selectedNodeId = this.value; renderPlanningStudio(); renderInspector();">
                ${{TOPOLOGY.devices.map(d => `<option value="${{d.mac}}" ${{activeDev && d.mac === activeDev.mac ? 'selected' : ''}}>${{d.name}} (${{d.ip}})</option>`).join('')}}
              </select>
            </div>
            <div style="font-size:12px; color:var(--text-secondary);">
              Click any VLAN badge on a port to cycle between <strong style="color:#34d399">NATIVE</strong> &rarr; <strong style="color:#60a5fa">TAGGED</strong> &rarr; <strong style="color:#f87171">BLOCKED</strong>
            </div>
          </div>
          <div style="overflow-x:auto;">
            <table class="port-matrix">
              <thead>
                <tr>
                  <th>Port</th>
                  <th>Port Name / Role</th>
                  <th>Click VLAN Badges to Pre-Plan Native / Tagged / Blocked State per Port</th>
                  <th>Quick Port Presets</th>
                </tr>
              </thead>
              <tbody>
                ${{portPlannerRowsHtml}}
              </tbody>
            </table>
          </div>
        </div>
      `;

      renderPlannerTopologyCanvas();
      renderPlannerSideEditor();
    }}

    function renderComputeK8sView() {{
      const container = document.getElementById('compute-container');
      if (!container) return;

      const vlanOptionsHtml = TOPOLOGY.vlans.map(v =>
        `<option value="${{v.vlan_id}}">VLAN ${{v.vlan_id}} — ${{v.name}} (${{v.subnet}})</option>`
      ).join('');

      const deviceOptionsHtml = TOPOLOGY.devices.map(d =>
        `<option value="${{d.mac}}">${{d.name}} (${{d.ip}})</option>`
      ).join('');

      const hypervisors = TOPOLOGY.clients.filter(c => c.node_type === 'hypervisor');
      const hypervisorOptionsHtml = hypervisors.length
        ? hypervisors.map(h => `<option value="${{h.mac}}">${{h.name}} (${{h.ip}} • ${{h.vswitch || 'vmbr0'}})</option>`).join('')
        : '<option value="">No Hypervisor Planned Yet (Bare-Metal / Switch Direct)</option>';

      const vmAndK8sNodes = TOPOLOGY.clients.filter(c =>
        c.node_type === 'hypervisor' || c.node_type === 'vm' || c.node_type === 'k8s_control_plane' || c.node_type === 'k8s_worker' || c.vm_host_mac || c.k8s_cluster
      );

      const vmK8sRowsHtml = vmAndK8sNodes.map(c => {{
        const hyp = c.vm_host_mac ? TOPOLOGY.clients.find(h => (h.mac || '').toLowerCase() === c.vm_host_mac.toLowerCase()) : null;
        const parentDev = hyp
          ? TOPOLOGY.devices.find(d => (d.mac || '').toLowerCase() === (hyp.parent_mac || '').toLowerCase())
          : TOPOLOGY.devices.find(d => (d.mac || '').toLowerCase() === (c.parent_mac || '').toLowerCase());
        const physPortIdx = hyp ? hyp.parent_port : c.parent_port;
        const physPortObj = (parentDev && physPortIdx != null)
          ? parentDev.ports.find(p => p.port_idx === physPortIdx)
          : null;

        let vlanOnTrunk = true;
        if (physPortObj && c.vlan_id != null) {{
          vlanOnTrunk = physPortObj.native_vlan === c.vlan_id || (physPortObj.tagged_vlans || []).includes(c.vlan_id);
        }}

        let badgeColor = '#0284c7';
        let badgeLabel = 'VM GUEST';
        if (c.node_type === 'k8s_control_plane') {{ badgeColor = '#2563eb'; badgeLabel = 'K8S CP'; }}
        if (c.node_type === 'k8s_worker') {{ badgeColor = '#059669'; badgeLabel = 'K8S WORKER'; }}
        if (c.node_type === 'hypervisor') {{ badgeColor = '#d97706'; badgeLabel = 'HYPERVISOR'; }}

        const computeSpec = c.node_type === 'hypervisor'
          ? `${{c.vcpu || 64}}C / ${{c.ram_gb || 256}}GB`
          : `${{c.vcpu || 4}} vCPU / ${{c.ram_gb || 16}}GB`;

        const k8sDetails = c.k8s_cluster
          ? `<span style="color:#93c5fd; font-weight:700;">${{escapeHtml(c.k8s_cluster)}}</span> &bull; ${{escapeHtml(c.k8s_cni || 'Cilium')}}<br/><span style="font-size:10px; color:var(--text-secondary);">Pod: ${{escapeHtml(c.k8s_pod_cidr || '10.244.0.0/16')}} &bull; VIP: ${{escapeHtml(c.k8s_api_vip || 'N/A')}}</span>`
          : (c.node_type === 'hypervisor' ? `<span style="color:#fcd34d; font-size:11px;">${{escapeHtml(c.hypervisor || 'Proxmox VE')}} • ${{escapeHtml(c.vswitch || 'vmbr0')}}</span>` : '<span style="color:var(--text-secondary);">Standard VM Workload</span>');

        return `
          <tr>
            <td>
              <span style="background:${{badgeColor}}; color:#fff; font-size:9.5px; font-weight:800; padding:2px 6px; border-radius:4px; margin-right:6px;">${{badgeLabel}}</span>
              <strong>${{escapeHtml(c.name)}}</strong>
            </td>
            <td>${{hyp ? `${{escapeHtml(hyp.name)}} (${{escapeHtml(hyp.vswitch || 'vmbr0')}})` : (c.node_type === 'hypervisor' ? escapeHtml(c.vswitch || 'vmbr0 (Host)') : 'Bare-Metal / Direct')}}</td>
            <td>${{parentDev ? `${{escapeHtml(parentDev.name)}} P${{physPortIdx || '?'}}` : 'Unassigned'}}</td>
            <td><span class="vlan-pill" style="background:${{c.vlan_color || '#3b82f6'}}33; border:1px solid ${{c.vlan_color || '#3b82f6'}}">VLAN ${{c.vlan_id}}</span> <strong style="font-family:monospace; margin-left:4px;">${{escapeHtml(c.ip)}}</strong></td>
            <td>
              ${{physPortObj
                ? (vlanOnTrunk
                    ? `<span class="cell-badge cell-native">&#x2705; VLAN ${{c.vlan_id}} Allowed on Trunk</span>`
                    : `<span class="cell-badge cell-blocked">&#x26D4; VLAN ${{c.vlan_id}} BLOCKED on P${{physPortIdx}}!</span>`)
                : '<span style="color:var(--text-muted)">No Trunk Port</span>'}}
            </td>
            <td>${{computeSpec}}</td>
            <td>${{k8sDetails}}</td>
            <td><button class="btn-mini" onclick="removeNodeFromPlanner('${{escapeHtml(c.id)}}', 'client')">&times;</button></td>
          </tr>
        `;
      }}).join('');

      container.innerHTML = `
        <div class="export-toolbar">
          <div>
            <h2 style="font-size:17px; font-weight:800; color:var(--text-primary); margin-bottom:4px;">&#x2638; Kubernetes, Hypervisor &amp; Endpoint Pre-Configuration</h2>
            <div style="font-size:12px; color:var(--text-secondary);">
              Full-page workspace for pre-planning Hypervisor vSwitch trunks, VM guests, Kubernetes clusters (CNI, Pod/Service CIDRs, API/Ingress VIPs), and static endpoint hosts.
            </div>
          </div>
          <div class="export-actions">
            <button class="btn-auth btn-apikey" onclick="quickDeployK8sClusterBlueprint()">+ Quick 3-Node K8s Cluster</button>
            <button class="btn-auth btn-login" onclick="switchView('planning')">&#x1F4D0; Back to Pre-Planning Studio</button>
          </div>
        </div>

        <!-- Full-Width Card: Hypervisor, VM & Kubernetes Cluster Topology -->
        <div class="planner-card" style="border-color:#3b82f6; margin-bottom:18px;">
          <div class="planner-card-header" style="background:rgba(59, 130, 246, 0.14);">
            <h3>1. Pre-Plan Hypervisor, VM &amp; Kubernetes Cluster Topology</h3>
            <span style="font-size:11px; color:#38bdf8;">Hypervisor vSwitch, VM Guest &amp; K8s CNI/VIP</span>
          </div>
          <div class="planner-card-body">
            <div class="planner-form-row">
              <div class="planner-input-group">
                <label>Virtualization / K8s Role</label>
                <select id="plan-vmk8s-type">
                  <option value="k8s_worker">Kubernetes Worker Node (VM / Bare-Metal)</option>
                  <option value="k8s_control_plane">Kubernetes Control Plane + API VIP</option>
                  <option value="vm">Virtual Machine Guest (Proxmox / ESXi)</option>
                  <option value="hypervisor">Hypervisor Host (Proxmox VE / ESXi Server)</option>
                </select>
              </div>
              <div class="planner-input-group">
                <label>Node Hostname</label>
                <input type="text" id="plan-vmk8s-name" placeholder="K8s-Prod-Worker-02" value="K8s-Prod-Worker-02" />
              </div>
              <div class="planner-input-group">
                <label>Assigned VLAN &amp; Node IP</label>
                <div style="display:flex; gap:6px;">
                  <select id="plan-vmk8s-vlan" style="flex:1;" onchange="document.getElementById('plan-vmk8s-ip').value = nextAvailableIpInVlan(parseInt(this.value,10))">${{vlanOptionsHtml}}</select>
                  <input type="text" id="plan-vmk8s-ip" value="10.10.20.22" style="width:125px;" />
                </div>
              </div>
            </div>
            <div class="planner-form-row">
              <div class="planner-input-group">
                <label>Hosted on Hypervisor (vSwitch Bridge)</label>
                <select id="plan-vmk8s-hyp">
                  ${{hypervisorOptionsHtml}}
                  <option value="">Bare-Metal (Direct to Physical Switch)</option>
                </select>
              </div>
              <div class="planner-input-group">
                <label>vCPU / RAM (GB) &amp; OS / vSwitch</label>
                <div style="display:flex; gap:6px;">
                  <input type="number" id="plan-vmk8s-cpu" value="8" min="1" max="128" style="width:65px;" title="vCPU Cores" />
                  <input type="number" id="plan-vmk8s-ram" value="32" min="1" max="1024" style="width:75px;" title="RAM (GB)" />
                  <input type="text" id="plan-vmk8s-os" value="Talos Linux K8s" style="flex:1;" placeholder="OS or vSwitch" />
                </div>
              </div>
              <div class="planner-input-group">
                <label>K8s Cluster Name &amp; CNI Plugin</label>
                <div style="display:flex; gap:6px;">
                  <input type="text" id="plan-vmk8s-cluster" value="prod-k8s-01" style="flex:1;" placeholder="Cluster" />
                  <input type="text" id="plan-vmk8s-cni" value="Cilium eBPF" style="width:125px;" placeholder="CNI" />
                </div>
              </div>
            </div>
            <div class="planner-form-row">
              <div class="planner-input-group">
                <label>K8s Pod CIDR / Service CIDR</label>
                <div style="display:flex; gap:6px;">
                  <input type="text" id="plan-vmk8s-podcidr" value="10.244.2.0/24" style="flex:1;" placeholder="Pod CIDR" />
                  <input type="text" id="plan-vmk8s-svccidr" value="10.96.0.0/12" style="flex:1;" placeholder="Service CIDR" />
                </div>
              </div>
              <div class="planner-input-group">
                <label>K8s API / MetalLB Ingress VIP</label>
                <input type="text" id="plan-vmk8s-vip" value="10.10.20.100" placeholder="10.10.20.100" />
              </div>
              <div style="display:flex; gap:8px; align-items:flex-end;">
                <button class="btn-auth btn-login" style="flex:1; justify-content:center;" onclick="addPlannedVmOrK8sFromForm()">
                  + Add VM / K8s Node
                </button>
                <button class="btn-auth btn-apikey" style="justify-content:center;" onclick="quickDeployK8sClusterBlueprint()" title="Auto-create 1 Control Plane + 2 Worker VMs on the selected VLAN">
                  + 3-Node K8s Cluster
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- Full-Width Card: Preconfigure Static Endpoints / Servers -->
        <div class="planner-card" style="margin-bottom:18px;">
          <div class="planner-card-header">
            <h3>2. Preconfigure Static Endpoints &amp; Server Hosts</h3>
            <span style="font-size:11px; color:#fbbf24;">Static IP &amp; Switch Port Assignment</span>
          </div>
          <div class="planner-card-body">
            <div class="planner-form-row">
              <div class="planner-input-group">
                <label>Endpoint / Server Name</label>
                <input type="text" id="plan-cl-name" placeholder="NAS-Backup-Vault" value="NAS-Backup-Vault" />
              </div>
              <div class="planner-input-group">
                <label>Pre-Allocated IPv4 Address</label>
                <input type="text" id="plan-cl-ip" placeholder="10.10.20.25" value="10.10.20.25" />
              </div>
              <div class="planner-input-group">
                <label>Assigned VLAN</label>
                <select id="plan-cl-vlan">${{vlanOptionsHtml}}</select>
              </div>
            </div>
            <div class="planner-form-row">
              <div class="planner-input-group">
                <label>Connected Switch / AP</label>
                <select id="plan-cl-dev">${{deviceOptionsHtml}}</select>
              </div>
              <div class="planner-input-group">
                <label>Switch Port #</label>
                <input type="number" id="plan-cl-port" value="4" min="1" max="52" />
              </div>
              <div style="display:flex; align-items:flex-end;">
                <button class="btn-auth btn-login" style="width:100%; justify-content:center;" onclick="addPlannedClient()">
                  + Add Pre-Addressed Host
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- Full-Width Schedule Table: Virtualization (Hypervisor / VM) & Kubernetes Cluster Topology -->
        <div class="matrix-device-card" style="border-color:rgba(59, 130, 246, 0.45);">
          <div class="matrix-device-header" style="background:rgba(30, 58, 138, 0.25);">
            <div>
              <strong style="font-size:15px;">&#x2638; Virtualization (Hypervisor / VM) &amp; Kubernetes Cluster Topology Schedule (${{vmAndK8sNodes.length}} Nodes)</strong>
              <span style="color:var(--text-secondary); font-size:12px; margin-left:10px;">
                Validates Hypervisor vSwitch 802.1Q VLAN Trunking, VM Guest Placement, and K8s Pod/Service/VIP Subnets
              </span>
            </div>
          </div>
          <div style="overflow-x:auto;">
            <table class="port-matrix">
              <thead>
                <tr>
                  <th>Node &amp; Role</th>
                  <th>Hypervisor Host / vSwitch</th>
                  <th>Physical Switch Trunk Port</th>
                  <th>VLAN &amp; Node IP</th>
                  <th>Physical Port Trunk Validation</th>
                  <th>Compute Specs</th>
                  <th>Kubernetes Cluster / CNI / Pod &amp; Svc CIDR / VIP</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                ${{vmK8sRowsHtml || '<tr><td colspan="8" style="color:var(--text-secondary);">No Hypervisors, VMs, or Kubernetes nodes planned yet. Use the form above to add them.</td></tr>'}}
              </tbody>
            </table>
          </div>
        </div>
      `;
    }}

    /* ============================================================================
       Visual Topology-Based Planner Canvas Engine
       ============================================================================ */
    let plannerCableMode = false;
    let plannerCableSource = null;
    let plannerSelectedEntityId = null; // device mac or client id
    let plannerTransform = {{ x: 30, y: 20, k: 0.78 }};
    let plannerPanning = false;
    let plannerPanStart = {{ x: 0, y: 0 }};
    let plannerDragNode = null;

    function togglePlannerCableMode() {{
      plannerCableMode = !plannerCableMode;
      plannerCableSource = null;
      renderPlanningStudio();
    }}

    function autoLayoutTopologyPlanner() {{
      computeDefaultHierarchicalLayout();
      savePositions();
      renderPlanningStudio();
    }}

    function centerPlannerCamera() {{
      const svg = document.getElementById('planner-topology-svg');
      const vp = document.getElementById('planner-vp-group');
      if (svg && vp) {{
        try {{
          const bbox = vp.getBBox();
          const vw = svg.clientWidth || svg.getBoundingClientRect().width;
          const vh = svg.clientHeight || svg.getBoundingClientRect().height;
          if (bbox.width > 0 && bbox.height > 0 && vw > 0 && vh > 0) {{
            const pad = 36;
            const availW = Math.max(100, vw - pad * 2);
            const availH = Math.max(100, vh - pad * 2);
            const k = Math.max(0.2, Math.min(1.25, Math.min(availW / bbox.width, availH / bbox.height)));
            const cx = bbox.x + bbox.width / 2;
            const cy = bbox.y + bbox.height / 2;
            plannerTransform = {{
              x: (vw / 2) - (cx * k),
              y: (vh / 2) - (cy * k),
              k: k,
            }};
            vp.setAttribute('transform', `translate(${{plannerTransform.x}}, ${{plannerTransform.y}}) scale(${{plannerTransform.k}})`);
            return;
          }}
        }} catch (e) {{}}
      }}
      plannerTransform = {{ x: 30, y: 20, k: 0.78 }};
      renderPlannerTopologyCanvas();
    }}

    function nextAvailableIpInVlan(vlanId) {{
      const v = getVlanById(vlanId);
      const prefix = (v.subnet || '10.10.10.1/24').split('/')[0].split('.').slice(0, 3).join('.');
      const usedOctets = new Set();
      TOPOLOGY.devices.forEach(d => {{
        if ((d.ip || '').startsWith(prefix + '.')) {{
          usedOctets.add(parseInt(d.ip.split('.')[3], 10));
        }}
      }});
      TOPOLOGY.clients.forEach(c => {{
        if ((c.ip || '').startsWith(prefix + '.')) {{
          usedOctets.add(parseInt(c.ip.split('.')[3], 10));
        }}
      }});
      for (let host = 20; host < 250; host++) {{
        if (!usedOctets.has(host)) return `${{prefix}}.${{host}}`;
      }}
      return `${{prefix}}.200`;
    }}

    function buildCatalogOptionsHtml(cat) {{
      return Object.entries(UNIFI_MODEL_CATALOG)
        .filter(([, spec]) => spec.cat === cat)
        .map(([key, spec]) => `<option value="${{key}}">${{escapeHtml(spec.label || key)}}</option>`)
        .join('');
    }}

    function quickDropCatalogHardware(selectId) {{
      const sel = document.getElementById(selectId);
      const key = sel ? sel.value : '';
      const spec = UNIFI_MODEL_CATALOG[key];
      if (!spec) return;
      const role = spec.role === 'gateway' || spec.role === 'ap' ? spec.role : 'switch';
      quickDropPlannedDevice(role, key, spec.ports || 1);
    }}

    function doesDeviceProvidePoe(dev) {{
      if (!dev) return false;
      if (dev.hardware_limits && dev.hardware_limits.poe) return true;
      const m = (dev.model || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
      const spec = UNIFI_MODEL_CATALOG[m];
      if (spec && spec.poeBudget > 0) return true;
      return (dev.ports || []).some(p => p.poe_enable);
    }}

    function deviceRequiresPoe(role, model) {{
      if (role === 'ap') return true;
      const m = (model || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
      const spec = UNIFI_MODEL_CATALOG[m];
      if (spec && (spec.poeDraw || 0) > 0) return true;
      return ['USWFLEX', 'USWFLEXMINI', 'USWFLEXMINI25G', 'USWULTRA', 'UCKG2P', 'ULTEPRO'].includes(m);
    }}

    function quickDropPlannedDevice(role, model, portCount) {{
      const defaultVlan = selectedVlanId !== null ? selectedVlanId : (TOPOLOGY.vlans[0] ? TOPOLOGY.vlans[0].vlan_id : 1);
      const countSameRole = TOPOLOGY.devices.filter(d => d.role === role).length + 1;
      const name = `${{model}}-${{countSameRole}} [PLANNED]`;
      const ip = nextAvailableIpInVlan(defaultVlan);
      const mac = `f4:92:bf:99:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}`;
      const allVlanIds = TOPOLOGY.vlans.map(v => v.vlan_id);

      // Prioritize PoE-providing switches/devices for PoE-powered hardware (APs, Flex switches, etc.)
      const needsPoe = deviceRequiresPoe(role, model);
      let parentDev = null;
      if (role !== 'gateway') {{
        if (needsPoe) {{
          parentDev =
            TOPOLOGY.devices.find(d => d.role === 'switch' && doesDeviceProvidePoe(d)) ||
            TOPOLOGY.devices.find(d => d.role !== 'ap' && doesDeviceProvidePoe(d)) ||
            TOPOLOGY.devices.find(d => d.role === 'switch') ||
            TOPOLOGY.devices.find(d => d.role === 'gateway') ||
            TOPOLOGY.devices[0];
        }} else {{
          parentDev =
            TOPOLOGY.devices.find(d => d.role === 'gateway') ||
            TOPOLOGY.devices.find(d => d.role === 'switch') ||
            TOPOLOGY.devices[0];
        }}
      }}
      const parentMac = (role !== 'gateway' && parentDev) ? parentDev.mac : '';
      const parentPortIdx = parentDev ? Math.min(parentDev.ports.length, countSameRole + 2) : 1;
      const devMaxSpeed = getDeviceMaxSpeedMbps({{ role: role, model: model, ports: [] }});
      const parentMaxSpeed = parentDev ? getDeviceMaxSpeedMbps(parentDev) : devMaxSpeed;
      const uplinkSpeed = Math.min(devMaxSpeed, parentMaxSpeed);
      const uplinkMedia = uplinkSpeed >= 10000
        ? 'SFP+ DAC Twinax (10G)'
        : (uplinkSpeed >= 2500 ? 'Cat6A RJ45 (2.5GBASE-T)' : 'Cat6 RJ45 Copper (1000BASE-T)');

      const devProvidesPoe = doesDeviceProvidePoe({{ model: model, ports: [] }});
      const ports = [];
      for (let i = 1; i <= portCount; i++) {{
        const isUp = (i === portCount && !!parentMac);
        ports.push({{
          port_idx: i,
          name: isUp ? `Port ${{i}} - Planned Uplink` : `Port ${{i}}`,
          enabled: true,
          up: isUp,
          speed: isUp ? uplinkSpeed : (devMaxSpeed >= 2500 && portCount <= 10 ? 2500 : 1000),
          max_speed: isUp ? devMaxSpeed : (devMaxSpeed >= 2500 && portCount <= 10 ? 2500 : 1000),
          media: isUp ? uplinkMedia : 'Cat6 RJ45 Copper (1000BASE-T)',
          poe_enable: devProvidesPoe,
          poe_power: 0,
          stp_state: 'forwarding',
          mode: 'trunk_all',
          profile_name: 'Planned Full Trunk',
          native_vlan: defaultVlan,
          tagged_vlans: allVlanIds.filter(v => v !== defaultVlan),
          allowed_vlans: allVlanIds.slice(),
          blocked_vlans: [],
          block_reasons: {{}},
          connected_items: []
        }});
      }}

      TOPOLOGY.devices.push({{
        id: `dev_planned_${{Date.now()}}`,
        mac: mac,
        name: name,
        model: model,
        type: role === 'gateway' ? 'udm' : (role === 'ap' ? 'uap' : 'usw'),
        role: role,
        ip: ip,
        version: 'Planned',
        online: true,
        planned: true,
        hardware_limits: {{
          ports: portCount,
          max_speed_mbps: devMaxSpeed,
          poe: doesDeviceProvidePoe({{ model: model, ports: [] }}),
          sfp_plus: devMaxSpeed >= 10000,
        }},
        uplink: parentMac ? {{
          uplink_mac: parentMac,
          uplink_remote_port: parentPortIdx,
          port_idx: portCount,
          speed: uplinkSpeed,
          media: uplinkMedia,
          type: 'wire'
        }} : {{}},
        ports: ports,
        vaps: [],
        active_vlans: allVlanIds.slice(),
        ports_with_blocks: 0
      }});

      Object.keys(layerNodePositions).forEach(k => {{
        const pPos = (parentMac && layerNodePositions[k][parentMac]) || {{ x: 480, y: 180 }};
        findNonOverlappingSpot(layerNodePositions[k], mac, pPos.x + 150, pPos.y + 165);
      }});
      savePositions();
      selectedNodeId = mac;
      plannerSelectedEntityId = mac;
      renderAll();
    }}

    function quickDropPlannedClient() {{
      const vlanId = selectedVlanId !== null ? selectedVlanId : (TOPOLOGY.vlans[1] ? TOPOLOGY.vlans[1].vlan_id : 1);
      const vObj = getVlanById(vlanId);
      const ip = nextAvailableIpInVlan(vlanId);
      const sw = TOPOLOGY.devices.find(d => d.role === 'switch') || TOPOLOGY.devices[0];
      const swMac = sw ? sw.mac : '';
      const swPort = sw ? Math.max(1, Math.min(sw.ports.length, TOPOLOGY.clients.length + 1)) : 1;

      const mac = `02:99:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}`;
      const clId = `client_${{mac}}`;
      const hostNum = TOPOLOGY.clients.length + 1;

      TOPOLOGY.clients.push({{
        id: clId,
        mac: mac,
        name: `Planned-Host-${{hostNum}} [PLANNED]`,
        hostname: `planned-host-${{hostNum}}`,
        ip: ip,
        vlan_id: vlanId,
        vlan_name: vObj.name,
        vlan_color: vObj.color,
        is_wired: true,
        parent_mac: swMac,
        parent_port: swPort,
        essid: '',
        signal: null,
        planned: true
      }});

      Object.keys(layerNodePositions).forEach(k => {{
        const pPos = (swMac && layerNodePositions[k][swMac]) || {{ x: 480, y: 360 }};
        findNonOverlappingSpot(layerNodePositions[k], clId, pPos.x, pPos.y + 135);
      }});
      savePositions();
      plannerSelectedEntityId = clId;
      renderAll();
    }}

    function allowVlanOnPortQuick(devMac, portIdx, vlanId) {{
      const dev = TOPOLOGY.devices.find(d => d.mac === devMac);
      if (!dev) return;
      const pt = dev.ports.find(p => p.port_idx === portIdx);
      if (!pt) return;
      pt.blocked_vlans = (pt.blocked_vlans || []).filter(v => v !== vlanId);
      if (pt.native_vlan !== vlanId && !(pt.tagged_vlans || []).includes(vlanId)) {{
        pt.tagged_vlans.push(vlanId);
        pt.tagged_vlans.sort((a, b) => a - b);
      }}
      renderAll();
    }}

    function quickDropPlannedVmOrK8s(nodeType) {{
      const defaultVlan = selectedVlanId !== null ? selectedVlanId : (TOPOLOGY.vlans[1] ? TOPOLOGY.vlans[1].vlan_id : 1);
      const vObj = getVlanById(defaultVlan);
      const ip = nextAvailableIpInVlan(defaultVlan);
      const sw = TOPOLOGY.devices.find(d => d.role === 'switch') || TOPOLOGY.devices[0];
      const swMac = sw ? sw.mac : '';
      const hyp = TOPOLOGY.clients.find(c => c.node_type === 'hypervisor');

      const mac = `52:54:00:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}`;
      const clId = `client_${{mac}}`;
      const idx = TOPOLOGY.clients.filter(c => c.node_type === nodeType).length + 1;

      let name = `VM-Guest-0${{idx}} [PLANNED]`;
      const entry = {{
        id: clId,
        mac: mac,
        name: name,
        hostname: name.toLowerCase(),
        ip: ip,
        vlan_id: defaultVlan,
        vlan_name: vObj.name,
        vlan_color: vObj.color,
        is_wired: true,
        parent_mac: hyp ? hyp.parent_mac : swMac,
        parent_port: hyp ? hyp.parent_port : 1,
        essid: '',
        signal: null,
        node_type: nodeType,
        planned: true
      }};

      if (nodeType === 'hypervisor') {{
        entry.name = `Proxmox-VE-Node-0${{idx}} [PLANNED]`;
        entry.hostname = `pve-node-0${{idx}}`;
        entry.hypervisor = 'Proxmox VE 8.2';
        entry.vswitch = 'vmbr0 (802.1Q Trunk)';
        entry.cpu_cores = 32;
        entry.ram_gb = 128;
        entry.parent_mac = swMac;
        entry.parent_port = 1;
      }} else if (nodeType === 'k8s_control_plane') {{
        entry.name = `K8s-Prod-CP-0${{idx}} [PLANNED]`;
        entry.hostname = `k8s-prod-cp-0${{idx}}`;
        entry.vm_host_mac = hyp ? hyp.mac : '';
        entry.vcpu = 4;
        entry.vram_gb = 16;
        entry.vm_os = 'Talos Linux v1.8';
        entry.k8s_cluster = 'prod-k8s-01';
        entry.k8s_role = 'control-plane';
        entry.k8s_cni = 'Cilium eBPF';
        entry.k8s_pod_cidr = `10.244.${{idx - 1}}.0/24`;
        entry.k8s_svc_cidr = '10.96.0.0/12';
        entry.k8s_vip = `${{ip.split('.').slice(0, 3).join('.')}}.100`;
      }} else if (nodeType === 'k8s_worker') {{
        entry.name = `K8s-Prod-Worker-0${{idx}} [PLANNED]`;
        entry.hostname = `k8s-prod-worker-0${{idx}}`;
        entry.vm_host_mac = hyp ? hyp.mac : '';
        entry.vcpu = 8;
        entry.vram_gb = 32;
        entry.vm_os = 'Talos Linux v1.8';
        entry.k8s_cluster = 'prod-k8s-01';
        entry.k8s_role = 'worker';
        entry.k8s_cni = 'Cilium eBPF';
        entry.k8s_pod_cidr = `10.244.${{idx + 1}}.0/24`;
        entry.k8s_svc_cidr = '10.96.0.0/12';
        entry.k8s_vip = '';
      }} else {{
        entry.name = `VM-App-Server-0${{idx}} [PLANNED]`;
        entry.hostname = `vm-app-0${{idx}}`;
        entry.vm_host_mac = hyp ? hyp.mac : '';
        entry.vcpu = 4;
        entry.vram_gb = 16;
        entry.vm_os = 'Ubuntu 24.04 LTS';
      }}

      TOPOLOGY.clients.push(entry);

      Object.keys(layerNodePositions).forEach(k => {{
        const anchorId = (entry.vm_host_mac && `client_${{entry.vm_host_mac}}`) || entry.parent_mac;
        const pPos = (anchorId && layerNodePositions[k][anchorId]) || {{ x: 480, y: 420 }};
        findNonOverlappingSpot(layerNodePositions[k], clId, pPos.x, pPos.y + 135);
      }});
      savePositions();
      plannerSelectedEntityId = clId;
      renderAll();
    }}

    function addPlannedVmOrK8sFromForm() {{
      const nodeType = document.getElementById('plan-vmk8s-type').value;
      const name = document.getElementById('plan-vmk8s-name').value.trim() || 'Planned-VM-K8s';
      const vlanId = parseInt(document.getElementById('plan-vmk8s-vlan').value, 10) || 1;
      const ip = document.getElementById('plan-vmk8s-ip').value.trim() || nextAvailableIpInVlan(vlanId);
      const hypMac = document.getElementById('plan-vmk8s-hyp').value;
      const cpu = parseInt(document.getElementById('plan-vmk8s-cpu').value, 10) || 4;
      const ram = parseInt(document.getElementById('plan-vmk8s-ram').value, 10) || 16;
      const osOrVswitch = document.getElementById('plan-vmk8s-os').value.trim() || 'Linux';
      const cluster = document.getElementById('plan-vmk8s-cluster').value.trim();
      const cni = document.getElementById('plan-vmk8s-cni').value.trim();
      const podCidr = document.getElementById('plan-vmk8s-podcidr').value.trim();
      const svcCidr = document.getElementById('plan-vmk8s-svccidr').value.trim();
      const vip = document.getElementById('plan-vmk8s-vip').value.trim();

      const vObj = getVlanById(vlanId);
      const hyp = hypMac ? TOPOLOGY.clients.find(c => c.mac === hypMac) : null;
      const sw = TOPOLOGY.devices.find(d => d.role === 'switch') || TOPOLOGY.devices[0];
      const swMac = hyp ? hyp.parent_mac : (sw ? sw.mac : '');
      const swPort = hyp ? hyp.parent_port : 1;

      const mac = `52:54:00:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}`;
      const clId = `client_${{mac}}`;

      const entry = {{
        id: clId,
        mac: mac,
        name: `${{name}} [PLANNED]`,
        hostname: name.toLowerCase().replace(/[^a-z0-9-]/g, '-'),
        ip: ip,
        vlan_id: vlanId,
        vlan_name: vObj.name,
        vlan_color: vObj.color,
        is_wired: true,
        parent_mac: swMac,
        parent_port: swPort,
        essid: '',
        signal: null,
        node_type: nodeType,
        planned: true
      }};

      if (nodeType === 'hypervisor') {{
        entry.hypervisor = 'Proxmox VE / ESXi';
        entry.vswitch = osOrVswitch || 'vmbr0 (802.1Q Trunk)';
        entry.cpu_cores = cpu;
        entry.ram_gb = ram;
      }} else {{
        entry.vm_host_mac = hyp ? hyp.mac : '';
        entry.vcpu = cpu;
        entry.vram_gb = ram;
        entry.vm_os = osOrVswitch;
        if (nodeType === 'k8s_control_plane' || nodeType === 'k8s_worker') {{
          entry.k8s_cluster = cluster || 'prod-k8s-01';
          entry.k8s_role = nodeType === 'k8s_control_plane' ? 'control-plane' : 'worker';
          entry.k8s_cni = cni || 'Cilium eBPF';
          entry.k8s_pod_cidr = podCidr || '10.244.1.0/24';
          entry.k8s_svc_cidr = svcCidr || '10.96.0.0/12';
          entry.k8s_vip = vip;
        }}
      }}

      TOPOLOGY.clients.push(entry);

      Object.keys(layerNodePositions).forEach(k => {{
        const anchorId = (entry.vm_host_mac && `client_${{entry.vm_host_mac}}`) || entry.parent_mac;
        const pPos = (anchorId && layerNodePositions[k][anchorId]) || {{ x: 480, y: 420 }};
        findNonOverlappingSpot(layerNodePositions[k], clId, pPos.x, pPos.y + 135);
      }});
      savePositions();
      plannerSelectedEntityId = clId;
      renderAll();
    }}

    function quickDeployK8sClusterBlueprint() {{
      const vlanSel = document.getElementById('plan-vmk8s-vlan');
      const vlanId = vlanSel ? parseInt(vlanSel.value, 10) : (selectedVlanId || (TOPOLOGY.vlans[1] ? TOPOLOGY.vlans[1].vlan_id : 1));
      const vObj = getVlanById(vlanId);
      const clusterName = (document.getElementById('plan-vmk8s-cluster') && document.getElementById('plan-vmk8s-cluster').value.trim()) || `k8s-vlan${{vlanId}}`;
      const hyp = TOPOLOGY.clients.find(c => c.node_type === 'hypervisor');
      const sw = TOPOLOGY.devices.find(d => d.role === 'switch') || TOPOLOGY.devices[0];
      const swMac = hyp ? hyp.parent_mac : (sw ? sw.mac : '');
      const swPort = hyp ? hyp.parent_port : 1;

      const specs = [
        {{ role: 'k8s_control_plane', suffix: 'CP-01', kRole: 'control-plane', cpu: 4, ram: 16, podIdx: 10, hasVip: true }},
        {{ role: 'k8s_worker', suffix: 'Worker-01', kRole: 'worker', cpu: 8, ram: 32, podIdx: 11, hasVip: false }},
        {{ role: 'k8s_worker', suffix: 'Worker-02', kRole: 'worker', cpu: 8, ram: 32, podIdx: 12, hasVip: false }}
      ];

      specs.forEach((sp, i) => {{
        const ip = nextAvailableIpInVlan(vlanId);
        const prefix = ip.split('.').slice(0, 3).join('.');
        const mac = `52:54:00:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}:${{Math.floor(10 + Math.random() * 89)}}`;
        const clId = `client_${{mac}}`;
        TOPOLOGY.clients.push({{
          id: clId,
          mac: mac,
          name: `${{clusterName}}-${{sp.suffix}} [PLANNED]`,
          hostname: `${{clusterName}}-${{sp.suffix.toLowerCase()}}`,
          ip: ip,
          vlan_id: vlanId,
          vlan_name: vObj.name,
          vlan_color: vObj.color,
          is_wired: true,
          parent_mac: swMac,
          parent_port: swPort,
          essid: '',
          signal: null,
          node_type: sp.role,
          vm_host_mac: hyp ? hyp.mac : '',
          vcpu: sp.cpu,
          vram_gb: sp.ram,
          vm_os: 'Talos Linux K8s',
          k8s_cluster: clusterName,
          k8s_role: sp.kRole,
          k8s_cni: 'Cilium eBPF',
          k8s_pod_cidr: `10.244.${{sp.podIdx}}.0/24`,
          k8s_svc_cidr: '10.96.0.0/12',
          k8s_vip: sp.hasVip ? `${{prefix}}.100` : '',
          planned: true
        }});

        Object.keys(layerNodePositions).forEach(k => {{
          const anchorId = (hyp && hyp.id) || swMac;
          const pPos = (anchorId && layerNodePositions[k][anchorId]) || {{ x: 480, y: 420 }};
          findNonOverlappingSpot(layerNodePositions[k], clId, pPos.x + (i - 1) * 185, pPos.y + 135);
        }});
      }});

      savePositions();
      renderAll();
    }}

    function getDeviceMaxSpeedMbps(dev) {{
      if (!dev) return 10000;
      if (dev.hardware_limits && dev.hardware_limits.max_speed_mbps) return dev.hardware_limits.max_speed_mbps;
      const m = (dev.model || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
      const spec = UNIFI_MODEL_CATALOG[m];
      if (spec && spec.maxSpeed) return spec.maxSpeed;
      if (dev.role === 'ap' || m.startsWith('U6') || m.startsWith('U7') || m.startsWith('UAP')) {{
        if (m.includes('U6ENT') || m.includes('U7')) return 2500;
        return 1000;
      }}
      if (m.includes('UCGULTRA') || m.includes('UCGMAX') || m.includes('UXGMAX')) return 2500;
      if (m.includes('UX') && !m.includes('UXGPRO')) return 1000;
      if (spec) {{
        if (spec.ports >= 24 || m.includes('PRO') || m.includes('FIBER') || m.includes('SE')) return 10000;
        if (m.includes('MAX') || m.includes('2500') || m.includes('ENTERPRISE')) return 10000;
      }}
      if (m.includes('LITE') || m.includes('FLEXMINI') || m.includes('US8P60')) return 1000;
      const portMax = Math.max(0, ...(dev.ports || []).map(p => Number(p.max_speed || p.speed || 0)));
      return portMax || 10000;
    }}

    function validateHardwareLink(parentDev, childDev) {{
      if (!parentDev || !childDev) return null;
      if (parentDev.role === 'ap' && childDev.role !== 'ap') {{
        return `Incompatible hardware: ${{childDev.name}} (${{childDev.role}}) cannot uplink through an AP (${{parentDev.name}}).`;
      }}
      if (childDev.role === 'gateway' && parentDev.role !== 'gateway') {{
        return `Incompatible hardware: Gateway (${{childDev.name}}) cannot be placed downstream of a ${{parentDev.role}} (${{parentDev.name}}).`;
      }}
      if ((parentDev.ports || []).length === 0) {{
        return `Incompatible hardware: ${{parentDev.name}} has no available switch/LAN ports.`;
      }}
      return null;
    }}

    function connectNodesInTopologyPlanner(sourceId, targetId) {{
      if (sourceId === targetId) return;
      const srcDev = TOPOLOGY.devices.find(d => d.mac === sourceId);
      const dstDev = TOPOLOGY.devices.find(d => d.mac === targetId);
      const srcCl = TOPOLOGY.clients.find(c => c.id === sourceId);
      const dstCl = TOPOLOGY.clients.find(c => c.id === targetId);

      // Case 1: Device -> Device uplink (enforce hardware role & speed limits)
      if (srcDev && dstDev) {{
        const err = validateHardwareLink(srcDev, dstDev);
        if (err) {{
          alert(err);
          plannerCableMode = false;
          plannerCableSource = null;
          renderPlanningStudio();
          return;
        }}
        const srcPort = srcDev.ports[0] ? srcDev.ports[0].port_idx : 1;
        const dstPort = dstDev.ports.length ? dstDev.ports[dstDev.ports.length - 1].port_idx : 1;
        const capSpeed = Math.min(getDeviceMaxSpeedMbps(srcDev), getDeviceMaxSpeedMbps(dstDev));
        const isMesh = srcDev.role === 'ap' && dstDev.role === 'ap';
        dstDev.uplink = {{
          uplink_mac: srcDev.mac,
          uplink_remote_port: srcPort,
          port_idx: dstPort,
          speed: isMesh ? Math.min(capSpeed, 1200) : capSpeed,
          type: isMesh ? 'wireless' : 'wire'
        }};
      }} else if (srcDev && dstCl) {{
        // Case 2: Switch/AP -> Client/Hypervisor
        dstCl.parent_mac = srcDev.mac;
        dstCl.parent_port = 1;
        dstCl.vm_host_mac = '';
      }} else if (srcCl && dstDev) {{
        srcCl.parent_mac = dstDev.mac;
        srcCl.parent_port = 1;
        srcCl.vm_host_mac = '';
      }} else if (srcCl && dstCl) {{
        // Case 3: Hypervisor <-> VM / K8s Node
        if (srcCl.node_type === 'hypervisor' && dstCl.node_type !== 'hypervisor') {{
          dstCl.vm_host_mac = srcCl.mac;
          dstCl.parent_mac = srcCl.parent_mac;
          dstCl.parent_port = srcCl.parent_port;
        }} else if (dstCl.node_type === 'hypervisor' && srcCl.node_type !== 'hypervisor') {{
          srcCl.vm_host_mac = dstCl.mac;
          srcCl.parent_mac = dstCl.parent_mac;
          srcCl.parent_port = dstCl.parent_port;
        }}
      }}

      plannerCableMode = false;
      plannerCableSource = null;
      renderAll();
    }}

    function renderPlannerTopologyCanvas() {{
      const svg = document.getElementById('planner-topology-svg');
      const vp = document.getElementById('planner-vp-group');
      const linksLayer = document.getElementById('planner-links-layer');
      const linkPillsLayer = document.getElementById('planner-link-pills-layer');
      const nodesLayer = document.getElementById('planner-nodes-layer');
      if (!svg || !vp || !linksLayer || !nodesLayer) return;

      vp.setAttribute('transform', `translate(${{plannerTransform.x}}, ${{plannerTransform.y}}) scale(${{plannerTransform.k}})`);
      linksLayer.innerHTML = '';
      if (linkPillsLayer) linkPillsLayer.innerHTML = '';
      nodesLayer.innerHTML = '';

      const positions = getCurrentPositionsMap();
      const plannerPillDescriptors = [];

      // Draw links
      TOPOLOGY.links.forEach(link => {{
        const srcPos = positions[link.source];
        const dstPos = positions[link.target];
        if (!srcPos || !dstPos) return;

        const ltStyle = getLinkTypeStyle(link);
        let stroke = (link.is_dedicated_isolated_line && link.dedicated_isolated_vlan)
          ? getVlanById(link.dedicated_isolated_vlan).color
          : ltStyle.color;
        let dash = ltStyle.dash || '';

        const spdStr = formatLinkSpeed(link.speed);
        const medStr = shortMediumLabel(link.medium);
        const bnTag = link.is_bottleneck ? (link.bottleneck_severity === 'critical' ? '⚠️ BOTTLENECK • ' : '⚡ CHOKE • ') : '';
        const dedTag = link.is_dedicated_isolated_line && link.dedicated_isolated_vlan ? `🔒 DEDICATED V${{link.dedicated_isolated_vlan}} • ` : '';
        const truncTag = (link.truncated_vlans && link.truncated_vlans.length) ? ` • ✂ TRUNC V${{link.truncated_vlans.join(',V')}}` : '';
        let label = link.kind === 'infrastructure'
          ? `${{bnTag}}${{dedTag}}${{spdStr}} ${{medStr}} • P${{link.source_port || '?'}}→P${{link.target_port || '?'}}${{truncTag}}`
          : `${{bnTag}}${{dedTag}}${{spdStr}} ${{medStr}} • V${{link.client_vlan}}`;

        if (selectedVlanId !== null) {{
          const v = getVlanById(selectedVlanId);
          if ((link.blocked_vlans || []).includes(selectedVlanId)) {{
            stroke = '#ef4444';
            dash = '4,5';
            label = `✂ TRUNCATED VLAN ${{selectedVlanId}} (${{spdStr}} ${{medStr}})`;
          }} else if ((link.allowed_vlans || []).includes(selectedVlanId) || link.client_vlan === selectedVlanId) {{
            stroke = link.is_bottleneck ? '#f59e0b' : v.color;
          }}
        }}

        const dx = dstPos.x - srcPos.x;
        const dy = dstPos.y - srcPos.y;
        const len = Math.hypot(dx, dy) || 1;
        const nx = -dy / len;
        const ny = dx / len;

        const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        g.style.opacity = '0.68';
        g.setAttribute('data-link-src', link.source);
        g.setAttribute('data-link-dst', link.target);
        if (link.is_bottleneck) {{
          const halo = document.createElementNS('http://www.w3.org/2000/svg', 'line');
          halo.setAttribute('x1', srcPos.x);
          halo.setAttribute('y1', srcPos.y);
          halo.setAttribute('x2', dstPos.x);
          halo.setAttribute('y2', dstPos.y);
          halo.setAttribute('stroke', link.bottleneck_severity === 'critical' ? '#ef4444' : '#f59e0b');
          halo.setAttribute('stroke-width', '7');
          halo.setAttribute('stroke-opacity', '0.24');
          g.appendChild(halo);
        }}

        const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        line.setAttribute('x1', srcPos.x);
        line.setAttribute('y1', srcPos.y);
        line.setAttribute('x2', dstPos.x);
        line.setAttribute('y2', dstPos.y);
        line.setAttribute('stroke', stroke);
        line.setAttribute('stroke-width', link.kind === 'infrastructure' ? '3' : '2');
        if (dash) line.setAttribute('stroke-dasharray', dash);
        g.appendChild(line);

        // Render dedicated parallel isolated VLAN lines in the Topology Planner canvas
        const isoList = (link.isolated_vlans_carried || []).filter(vid =>
          selectedVlanId === null || selectedVlanId === vid
        );
        if (link.is_dedicated_isolated_line && isoList.length > 0) {{
          const isoVlanObj = getVlanById(isoList[0]);
          [-4, 4].forEach(offsetPx => {{
            const dLine = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            dLine.setAttribute('x1', srcPos.x + nx * offsetPx);
            dLine.setAttribute('y1', srcPos.y + ny * offsetPx);
            dLine.setAttribute('x2', dstPos.x + nx * offsetPx);
            dLine.setAttribute('y2', dstPos.y + ny * offsetPx);
            dLine.setAttribute('stroke', isoVlanObj.color);
            dLine.setAttribute('stroke-width', '1.4');
            dLine.setAttribute('stroke-dasharray', '6,3,2,3');
            g.appendChild(dLine);
          }});
        }} else if (link.kind === 'infrastructure' && isoList.length > 0) {{
          isoList.forEach((isoVid, idx) => {{
            const side = (idx % 2 === 0) ? 1 : -1;
            const tier = Math.floor(idx / 2) + 1;
            const offsetPx = side * (3.8 + tier * 2.8);
            const isoVlanObj = getVlanById(isoVid);
            const dLine = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            dLine.setAttribute('x1', srcPos.x + nx * offsetPx);
            dLine.setAttribute('y1', srcPos.y + ny * offsetPx);
            dLine.setAttribute('x2', dstPos.x + nx * offsetPx);
            dLine.setAttribute('y2', dstPos.y + ny * offsetPx);
            dLine.setAttribute('stroke', isoVlanObj.color);
            dLine.setAttribute('stroke-width', '1.5');
            dLine.setAttribute('stroke-dasharray', '6,3,2,3');
            g.appendChild(dLine);
          }});
        }}

        // Render perpendicular Truncation Stop Bar (⊣) if VLANs are truncated on this trunk
        if (link.kind === 'infrastructure' && link.truncated_vlans && link.truncated_vlans.length > 0) {{
          const tx = srcPos.x + dx * 0.24;
          const ty = srcPos.y + dy * 0.24;
          const stopBar = document.createElementNS('http://www.w3.org/2000/svg', 'line');
          stopBar.setAttribute('x1', tx - nx * 9);
          stopBar.setAttribute('y1', ty - ny * 9);
          stopBar.setAttribute('x2', tx + nx * 9);
          stopBar.setAttribute('y2', ty + ny * 9);
          stopBar.setAttribute('stroke', '#fb7185');
          stopBar.setAttribute('stroke-width', '2.8');
          stopBar.setAttribute('stroke-linecap', 'round');
          g.appendChild(stopBar);
        }}

        const midX = (srcPos.x + dstPos.x) / 2;
        const midY = (srcPos.y + dstPos.y) / 2;
        const boxW = Math.max(88, label.length * 5.1 + 16);
        const boxH = 17;

        const pillTarget = linkPillsLayer || g;
        const pGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        pGroup.setAttribute('data-link-src', link.source);
        pGroup.setAttribute('data-link-dst', link.target);
        pGroup.setAttribute('data-orig-midx', String(midX));
        pGroup.setAttribute('data-orig-midy', String(midY));

        const pRect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        pRect.setAttribute('x', midX - boxW / 2);
        pRect.setAttribute('y', midY - boxH / 2);
        pRect.setAttribute('width', boxW);
        pRect.setAttribute('height', boxH);
        pRect.setAttribute('rx', '4');
        pRect.setAttribute('fill', link.is_bottleneck ? (link.bottleneck_severity === 'critical' ? '#3b0712' : '#3b2106') : '#0f172ae6');
        pRect.setAttribute('stroke', link.is_bottleneck ? (link.bottleneck_severity === 'critical' ? '#ef4444' : '#f59e0b') : stroke);
        pRect.setAttribute('stroke-width', '1');
        pGroup.appendChild(pRect);

        const pBar = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        pBar.setAttribute('x', midX - boxW / 2 + 1.5);
        pBar.setAttribute('y', midY - boxH / 2 + 2);
        pBar.setAttribute('width', '3');
        pBar.setAttribute('height', String(boxH - 4));
        pBar.setAttribute('rx', '1');
        pBar.setAttribute('fill', ltStyle.color);
        pGroup.appendChild(pBar);

        const txt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        txt.setAttribute('x', midX + 2);
        txt.setAttribute('y', midY + 3.5);
        txt.setAttribute('text-anchor', 'middle');
        txt.setAttribute('fill', link.is_bottleneck ? '#fde68a' : '#e2e8f0');
        txt.setAttribute('font-size', '8.6');
        txt.setAttribute('font-weight', '700');
        txt.textContent = label;
        pGroup.appendChild(txt);
        pillTarget.appendChild(pGroup);

        plannerPillDescriptors.push({{
          pillRect: pRect,
          typeBar: pBar,
          t1: txt,
          t2: null,
          srcPos,
          dstPos,
          boxW,
          boxH,
          tFrac: 0.5
        }});

        linksLayer.appendChild(g);
      }});

      const wan = ensureWanConfig();
      const activeWanIsp = getActiveWanIsp();
      const inFailover = isFailoverModeActive();
      const gwDev = TOPOLOGY.devices.find(d => d.role === 'gateway') || TOPOLOGY.devices[0];

      // Draw ISP WAN Links & Draggable ISP Blocks in Topology Planner Canvas
      (wan.isps || []).forEach(isp => {{
        const ispPos = positions[isp.id] || {{ x: 300, y: 65 }};
        const targetGw = TOPOLOGY.devices.find(d => d.mac === (isp.gateway_mac || '').toLowerCase()) || gwDev;
        const gwPos = targetGw ? positions[targetGw.mac] : null;
        const isThisActive = activeWanIsp && activeWanIsp.id === isp.id;
        const isPrimaryFailed = inFailover && isp.role === 'primary';
        const allowsVlan = selectedVlanId === null || (isp.allowed_vlans || []).includes(selectedVlanId);

        if (gwPos) {{
          const wg = document.createElementNS('http://www.w3.org/2000/svg', 'g');
          wg.style.opacity = allowsVlan ? '0.72' : '0.22';
          wg.setAttribute('data-link-src', isp.id);
          wg.setAttribute('data-link-dst', targetGw.mac);
          const wPillTarget = linkPillsLayer || wg;
          const wLine = document.createElementNS('http://www.w3.org/2000/svg', 'line');
          wLine.setAttribute('x1', ispPos.x);
          wLine.setAttribute('y1', ispPos.y);
          wLine.setAttribute('x2', gwPos.x);
          wLine.setAttribute('y2', gwPos.y);
          wLine.setAttribute('stroke', isPrimaryFailed ? '#ef4444' : (isThisActive ? '#10b981' : '#f59e0b'));
          wLine.setAttribute('stroke-width', isThisActive ? '3' : '2');
          if (!isThisActive || isPrimaryFailed) wLine.setAttribute('stroke-dasharray', '6,4');
          wg.appendChild(wLine);

          const wanTFrac = 0.5;
          const mx = (ispPos.x + gwPos.x) / 2;
          const my = (ispPos.y + gwPos.y) / 2;
          const wLabel = `${{isp.wan_id}}→P${{isp.gateway_port || '?'}} (${{formatLinkSpeed(isp.speed_down_mbps)}}/${{formatLinkSpeed(isp.speed_up_mbps)}})`;
          const wBoxW = Math.max(96, wLabel.length * 5.2 + 16);
          const wBoxH = 17;
          const wanColor = isPrimaryFailed ? '#ef4444' : (isThisActive ? '#10b981' : '#f59e0b');

          const wRect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          wRect.setAttribute('x', mx - wBoxW / 2);
          wRect.setAttribute('y', my - wBoxH / 2);
          wRect.setAttribute('width', wBoxW);
          wRect.setAttribute('height', wBoxH);
          wRect.setAttribute('rx', '4');
          wRect.setAttribute('fill', isPrimaryFailed ? '#450a0a' : (isThisActive ? '#064e3b' : '#1e293b'));
          wRect.setAttribute('stroke', wanColor);
          wRect.setAttribute('stroke-width', '1.1');
          wPillTarget.appendChild(wRect);

          const wBar = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          wBar.setAttribute('x', mx - wBoxW / 2 + 1.5);
          wBar.setAttribute('y', my - wBoxH / 2 + 2);
          wBar.setAttribute('width', '3');
          wBar.setAttribute('height', String(wBoxH - 4));
          wBar.setAttribute('rx', '1');
          wBar.setAttribute('fill', wanColor);
          wPillTarget.appendChild(wBar);

          const wTxt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          wTxt.setAttribute('x', mx + 2);
          wTxt.setAttribute('y', my + 3.5);
          wTxt.setAttribute('text-anchor', 'middle');
          wTxt.setAttribute('fill', isPrimaryFailed ? '#fca5a5' : (isThisActive ? '#6ee7b7' : '#fde68a'));
          wTxt.setAttribute('font-size', '8.5');
          wTxt.setAttribute('font-weight', '800');
          wTxt.textContent = wLabel;
          wPillTarget.appendChild(wTxt);

          plannerPillDescriptors.push({{
            pillRect: wRect,
            typeBar: wBar,
            t1: wTxt,
            t2: null,
            srcPos: ispPos,
            dstPos: gwPos,
            boxW: wBoxW,
            boxH: wBoxH,
            tFrac: wanTFrac
          }});

          linksLayer.appendChild(wg);
        }}

        const isSel = plannerSelectedEntityId === isp.id;
        const ig = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        ig.setAttribute('class', allowsVlan ? 'draggable-node' : 'locked-node');
        ig.setAttribute('transform', `translate(${{ispPos.x - 86}}, ${{ispPos.y - 28}})`);
        ig.style.opacity = allowsVlan ? '1' : '0.25';

        ig.addEventListener('mousedown', (e) => {{
          if (e.button !== 0) return;
          e.stopPropagation();
          plannerSelectedEntityId = isp.id;
          if (!allowsVlan) {{
            renderPlannerSideEditor();
            return;
          }}
          plannerDragNode = {{
            id: isp.id,
            el: ig,
            ox: 86,
            oy: 28,
            startX: e.clientX,
            startY: e.clientY,
            origX: ispPos.x,
            origY: ispPos.y,
            moved: false
          }};
        }});

        const iRect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        iRect.setAttribute('width', '172');
        iRect.setAttribute('height', '56');
        iRect.setAttribute('rx', '8');
        iRect.setAttribute('fill', isPrimaryFailed ? '#2a0a12' : (isThisActive ? '#052e24' : '#0f172a'));
        iRect.setAttribute('stroke', isSel ? '#ffffff' : (isPrimaryFailed ? '#ef4444' : (isThisActive ? '#10b981' : '#f59e0b')));
        iRect.setAttribute('stroke-width', isSel || isThisActive ? '2.4' : '1.5');
        ig.appendChild(iRect);

        const it1 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        it1.setAttribute('x', '8');
        it1.setAttribute('y', '18');
        it1.setAttribute('fill', '#f8fafc');
        it1.setAttribute('font-size', '10.2');
        it1.setAttribute('font-weight', '800');
        it1.textContent = `${{isp.wan_id}}: ${{isp.name.length > 18 ? isp.name.slice(0, 17) + '…' : isp.name}}`;
        ig.appendChild(it1);

        const it2 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        it2.setAttribute('x', '8');
        it2.setAttribute('y', '33');
        it2.setAttribute('fill', '#93c5fd');
        it2.setAttribute('font-size', '9');
        it2.textContent = `${{formatLinkSpeed(isp.speed_down_mbps)}}↓/${{formatLinkSpeed(isp.speed_up_mbps)}}↑ • ${{isp.public_ip || 'DHCP'}}`;
        ig.appendChild(it2);

        const it3 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        it3.setAttribute('x', '8');
        it3.setAttribute('y', '47');
        it3.setAttribute('fill', isPrimaryFailed ? '#fca5a5' : (isThisActive ? '#6ee7b7' : '#fcd34d'));
        it3.setAttribute('font-size', '8.2');
        it3.setAttribute('font-weight', '700');
        it3.textContent = isPrimaryFailed ? '🔴 OUTAGE (FAILED OVER)' : (isThisActive ? '🟢 ACTIVE WAN' : `🟡 FAILOVER TIER ${{isp.priority}}`);
        ig.appendChild(it3);

        nodesLayer.appendChild(ig);
      }});

      // Draw infrastructure devices
      TOPOLOGY.devices.forEach(dev => {{
        const pos = positions[dev.mac] || {{ x: 300, y: 150 }};
        const hasVlan = selectedVlanId === null ||
          dev.ports.some(p => p.native_vlan === selectedVlanId || (p.tagged_vlans || []).includes(selectedVlanId)) ||
          (dev.vaps || []).some(vap => vap.vlan_id === selectedVlanId);

        const isSel = (plannerSelectedEntityId || selectedNodeId) === dev.mac;
        const isCableSrc = plannerCableSource === dev.mac;

        const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        g.style.opacity = '0.68';
        g.setAttribute('class', hasVlan ? 'draggable-node' : 'locked-node');
        g.setAttribute('transform', `translate(${{pos.x - 95}}, ${{pos.y - 34}})`);
        g.style.opacity = hasVlan ? '1' : '0.28';

        g.addEventListener('mousedown', (e) => {{
          if (e.button !== 0) return;
          e.stopPropagation();
          if (plannerCableMode) {{
            if (!plannerCableSource) {{
              plannerCableSource = dev.mac;
              renderPlanningStudio();
            }} else {{
              connectNodesInTopologyPlanner(plannerCableSource, dev.mac);
            }}
            return;
          }}
          plannerSelectedEntityId = dev.mac;
          selectedNodeId = dev.mac;
          if (!hasVlan) {{
            renderPlannerSideEditor();
            return;
          }}
          plannerDragNode = {{
            id: dev.mac,
            el: g,
            ox: 95,
            oy: 34,
            startX: e.clientX,
            startY: e.clientY,
            origX: pos.x,
            origY: pos.y,
            moved: false
          }};
        }});

        const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        rect.setAttribute('width', '190');
        rect.setAttribute('height', '68');
        rect.setAttribute('rx', '9');
        rect.setAttribute('fill', dev.planned ? '#172554' : '#1e293b');
        rect.setAttribute('stroke', isCableSrc ? '#f59e0b' : (isSel ? '#ffffff' : (dev.planned ? '#60a5fa' : '#3b82f6')));
        rect.setAttribute('stroke-width', isSel || isCableSrc ? '2.8' : '1.6');
        if (dev.planned) rect.setAttribute('stroke-dasharray', '5,3');
        g.appendChild(rect);

        const title = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        title.setAttribute('x', '10');
        title.setAttribute('y', '22');
        title.setAttribute('fill', '#f8fafc');
        title.setAttribute('font-size', '11.5');
        title.setAttribute('font-weight', '700');
        title.textContent = dev.name.length > 23 ? dev.name.slice(0, 22) + '…' : dev.name;
        g.appendChild(title);

        const sub = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        sub.setAttribute('x', '10');
        sub.setAttribute('y', '39');
        sub.setAttribute('fill', '#93c5fd');
        sub.setAttribute('font-size', '10');
        sub.textContent = `${{dev.role.toUpperCase()}} • ${{dev.ip}}`;
        g.appendChild(sub);

        const meta = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        meta.setAttribute('x', '10');
        meta.setAttribute('y', '56');
        meta.setAttribute('fill', '#94a3b8');
        meta.setAttribute('font-size', '9.5');
        meta.textContent = `${{dev.ports.length}} Ports • ${{dev.active_vlans.length}} VLANs`;
        g.appendChild(meta);

        nodesLayer.appendChild(g);
      }});

      // Draw clients, Hypervisors, VMs, and Kubernetes Nodes
      TOPOLOGY.clients.forEach(cl => {{
        const pos = positions[cl.id] || {{ x: 300, y: 380 }};
        const isHypervisor = cl.node_type === 'hypervisor';
        const isK8sCp = cl.node_type === 'k8s_control_plane';
        const isK8sWorker = cl.node_type === 'k8s_worker';
        const isVm = cl.node_type === 'vm' || isK8sCp || isK8sWorker;

        const hostedVmHasVlan = isHypervisor && selectedVlanId !== null &&
          TOPOLOGY.clients.some(vm => vm.vm_host_mac === cl.mac && vm.vlan_id === selectedVlanId);
        const hasVlan = selectedVlanId === null || cl.vlan_id === selectedVlanId || hostedVmHasVlan;
        const isSel = plannerSelectedEntityId === cl.id;
        const isCableSrc = plannerCableSource === cl.id;

        const boxW = isHypervisor ? 168 : (isVm ? 156 : 136);
        const boxH = isHypervisor ? 58 : (isVm ? 54 : 44);
        const halfW = boxW / 2;
        const halfH = boxH / 2;

        const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        g.style.opacity = '0.68';
        g.setAttribute('class', hasVlan ? 'draggable-node' : 'locked-node');
        g.setAttribute('transform', `translate(${{pos.x - halfW}}, ${{pos.y - halfH}})`);
        g.style.opacity = hasVlan ? '1' : '0.2';

        g.addEventListener('mousedown', (e) => {{
          if (e.button !== 0) return;
          e.stopPropagation();
          if (plannerCableMode) {{
            if (!plannerCableSource) {{
              plannerCableSource = cl.id;
              renderPlanningStudio();
            }} else {{
              connectNodesInTopologyPlanner(plannerCableSource, cl.id);
            }}
            return;
          }}
          plannerSelectedEntityId = cl.id;
          if (!hasVlan) {{
            renderPlannerSideEditor();
            return;
          }}
          plannerDragNode = {{
            id: cl.id,
            el: g,
            ox: halfW,
            oy: halfH,
            startX: e.clientX,
            startY: e.clientY,
            origX: pos.x,
            origY: pos.y,
            moved: false
          }};
        }});

        const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        rect.setAttribute('width', String(boxW));
        rect.setAttribute('height', String(boxH));
        rect.setAttribute('rx', '7');
        rect.setAttribute('fill', isHypervisor ? '#1e1b4b' : (isK8sCp || isK8sWorker ? '#0c243c' : '#0f172a'));
        rect.setAttribute('stroke', isCableSrc ? '#f59e0b' : (isSel ? '#ffffff' : (isHypervisor ? '#f59e0b' : (cl.vlan_color || '#3b82f6'))));
        rect.setAttribute('stroke-width', isSel || isCableSrc ? '2.5' : '1.6');
        if (cl.planned) rect.setAttribute('stroke-dasharray', '4,3');
        g.appendChild(rect);

        if (isHypervisor || isVm) {{
          let badgeText = 'VM GUEST';
          let badgeBg = '#7c3aed';
          if (isHypervisor) {{ badgeText = 'HYPERVISOR'; badgeBg = '#d97706'; }}
          else if (isK8sCp) {{ badgeText = 'K8S CP'; badgeBg = '#2563eb'; }}
          else if (isK8sWorker) {{ badgeText = 'K8S WORKER'; badgeBg = '#0284c7'; }}

          const bRect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          const bW = badgeText.length * 5.2 + 8;
          bRect.setAttribute('x', String(boxW - bW - 5));
          bRect.setAttribute('y', '4');
          bRect.setAttribute('width', String(bW));
          bRect.setAttribute('height', '12');
          bRect.setAttribute('rx', '3');
          bRect.setAttribute('fill', badgeBg);
          g.appendChild(bRect);

          const bTxt = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          bTxt.setAttribute('x', String(boxW - bW / 2 - 5));
          bTxt.setAttribute('y', '12.5');
          bTxt.setAttribute('text-anchor', 'middle');
          bTxt.setAttribute('fill', '#ffffff');
          bTxt.setAttribute('font-size', '7.5');
          bTxt.setAttribute('font-weight', '800');
          bTxt.textContent = badgeText;
          g.appendChild(bTxt);
        }}

        const t1 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        t1.setAttribute('x', '8');
        t1.setAttribute('y', '16');
        t1.setAttribute('fill', '#f8fafc');
        t1.setAttribute('font-size', '10');
        t1.setAttribute('font-weight', '700');
        t1.textContent = cl.name.length > 17 ? cl.name.slice(0, 16) + '…' : cl.name;
        g.appendChild(t1);

        const t2 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        t2.setAttribute('x', '8');
        t2.setAttribute('y', '31');
        t2.setAttribute('fill', '#94a3b8');
        t2.setAttribute('font-size', '9.5');
        t2.textContent = `V${{cl.vlan_id}} • ${{cl.ip}}`;
        g.appendChild(t2);

        if (isHypervisor || isVm) {{
          const t3 = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          t3.setAttribute('x', '8');
          t3.setAttribute('y', '45');
          t3.setAttribute('fill', isHypervisor ? '#fcd34d' : '#7dd3fc');
          t3.setAttribute('font-size', '8.5');
          t3.setAttribute('font-weight', '600');
          if (isHypervisor) {{
            t3.textContent = `${{cl.vswitch || 'vmbr0'}}`;
          }} else if (isK8sCp || isK8sWorker) {{
            t3.textContent = `${{cl.k8s_cluster || 'k8s'}} • ${{cl.k8s_pod_cidr || 'Pod CIDR'}}`;
          }} else {{
            t3.textContent = `${{cl.vcpu || 4}} vCPU / ${{cl.vram_gb || 8}}GB`;
          }}
          g.appendChild(t3);
        }}

        nodesLayer.appendChild(g);
      }});

      resolveLinkPillOverlaps(positions, plannerPillDescriptors, true);

      // Attach pan/drag handlers once on the planner SVG
      svg.onmousedown = (e) => {{
        if (e.button !== 0 || plannerDragNode) return;
        plannerPanning = true;
        plannerPanStart = {{ x: e.clientX - plannerTransform.x, y: e.clientY - plannerTransform.y }};
      }};
      function updatePlannerLinksInDom(nodeId) {{
        const linkGroups = document.querySelectorAll('#planner-links-layer > g');
        linkGroups.forEach(lg => {{
          const src = lg.getAttribute('data-link-src');
          const dst = lg.getAttribute('data-link-dst');
          if (src !== nodeId && dst !== nodeId) return;
          const sp = positions[src];
          const dp = positions[dst];
          if (!sp || !dp) return;
          lg.querySelectorAll('line').forEach(ln => {{
            ln.setAttribute('x1', sp.x);
            ln.setAttribute('y1', sp.y);
            ln.setAttribute('x2', dp.x);
            ln.setAttribute('y2', dp.y);
          }});
        }});
        const pillGroups = document.querySelectorAll('#planner-link-pills-layer > g');
        pillGroups.forEach(pg => {{
          const src = pg.getAttribute('data-link-src');
          const dst = pg.getAttribute('data-link-dst');
          if (src !== nodeId && dst !== nodeId) return;
          const sp = positions[src];
          const dp = positions[dst];
          if (!sp || !dp) return;
          const origMx = parseFloat(pg.getAttribute('data-orig-midx'));
          const origMy = parseFloat(pg.getAttribute('data-orig-midy'));
          if (!isNaN(origMx) && !isNaN(origMy)) {{
            const newMx = (sp.x + dp.x) / 2;
            const newMy = (sp.y + dp.y) / 2;
            pg.setAttribute('transform', `translate(${{newMx - origMx}}, ${{newMy - origMy}})`);
          }}
        }});
      }}

      svg.onmousemove = (e) => {{
        if (plannerDragNode) {{
          const dx = (e.clientX - plannerDragNode.startX) / plannerTransform.k;
          const dy = (e.clientY - plannerDragNode.startY) / plannerTransform.k;
          if (Math.abs(dx) > 2 || Math.abs(dy) > 2) plannerDragNode.moved = true;
          const nx = plannerDragNode.origX + dx;
          const ny = plannerDragNode.origY + dy;
          positions[plannerDragNode.id] = {{ x: nx, y: ny }};
          plannerDragNode.el.setAttribute('transform', `translate(${{nx - plannerDragNode.ox}}, ${{ny - plannerDragNode.oy}})`);
          updatePlannerLinksInDom(plannerDragNode.id);
          return;
        }}
        if (!plannerPanning) return;
        plannerTransform.x = e.clientX - plannerPanStart.x;
        plannerTransform.y = e.clientY - plannerPanStart.y;
        vp.setAttribute('transform', `translate(${{plannerTransform.x}}, ${{plannerTransform.y}}) scale(${{plannerTransform.k}})`);
      }};
      svg.onmouseup = () => {{
        if (plannerDragNode) {{
          const wasMoved = plannerDragNode.moved;
          const draggedId = plannerDragNode.id;
          plannerDragNode = null;
          if (wasMoved) {{
            resolveCollisionsInMap(positions, draggedId);
            savePositions();
          }}
          renderPlannerTopologyCanvas();
          renderPlannerSideEditor();
        }}
        plannerPanning = false;
      }};
      svg.onwheel = (e) => {{
        e.preventDefault();
        const factor = e.deltaY < 0 ? 1.1 : 0.9;
        plannerTransform.k = Math.min(2.2, Math.max(0.35, plannerTransform.k * factor));
        vp.setAttribute('transform', `translate(${{plannerTransform.x}}, ${{plannerTransform.y}}) scale(${{plannerTransform.k}})`);
      }};
    }}

    function buildMediumOptionsHtml(currentVal, maxSpeedMbps = 40000) {{
      const presets = [
        {{ val: 'Cat6 RJ45 Copper (1000BASE-T)', minSpd: 100 }},
        {{ val: 'Cat6A RJ45 (2.5GBASE-T)', minSpd: 2500 }},
        {{ val: '1G SFP Fiber (1000BASE-SX/LX)', minSpd: 1000 }},
        {{ val: 'SFP+ Single-Mode Fiber (10G)', minSpd: 10000 }},
        {{ val: 'SFP+ Multimode OM3/OM4 Fiber (10G)', minSpd: 10000 }},
        {{ val: 'SFP+ DAC Twinax (10G)', minSpd: 10000 }},
        {{ val: 'SFP28 Fiber (25G)', minSpd: 25000 }},
        {{ val: 'QSFP+ Fiber (40G)', minSpd: 40000 }},
        {{ val: 'Cat5e RJ45 (100BASE-TX)', minSpd: 100 }},
        {{ val: 'WiFi Wireless Mesh (AirLink)', minSpd: 100 }},
        {{ val: 'VirtIO vSwitch Bridge (vmbr0)', minSpd: 100 }},
      ];
      const hasCurr = presets.some(p => p.val === currentVal);
      const opts = hasCurr ? presets : [{{ val: currentVal, minSpd: 100 }}, ...presets];
      return opts.map(p => {{
        const disabled = p.minSpd > maxSpeedMbps ? 'disabled' : '';
        const sel = p.val === currentVal ? 'selected' : '';
        return `<option value="${{escapeHtml(p.val)}}" ${{sel}} ${{disabled}}>${{escapeHtml(p.val)}}</option>`;
      }}).join('');
    }}

    function renderPlannerSideEditor() {{
      const panel = document.getElementById('planner-side-editor');
      if (!panel) return;

      const wan = ensureWanConfig();
      const targetId = plannerSelectedEntityId || selectedNodeId || (TOPOLOGY.devices[0] && TOPOLOGY.devices[0].mac);
      const isp = (wan.isps || []).find(i => i.id === targetId);
      const dev = TOPOLOGY.devices.find(d => d.mac === targetId);
      const cl = TOPOLOGY.clients.find(c => c.id === targetId);

      const vlanOpts = TOPOLOGY.vlans.map(v =>
        `<option value="${{v.vlan_id}}">VLAN ${{v.vlan_id}}</option>`
      ).join('');

      if (isp) {{
        const isActive = getActiveWanIsp() && getActiveWanIsp().id === isp.id;
        panel.innerHTML = `
          <div style="border-bottom:1px solid var(--border); padding-bottom:8px;">
            <span style="font-size:10px; font-weight:800; color:#34d399; text-transform:uppercase;">Selected ISP / WAN Uplink (${{isp.wan_id}})</span>
            <h4 style="font-size:14px; margin-top:2px;">${{isp.name}}</h4>
          </div>
          <div class="planner-input-group">
            <label>ISP Name &amp; Public IPv4</label>
            <input type="text" value="${{isp.name}}" onchange="updatePlannedIspProps('${{isp.id}}', 'name', this.value)" style="margin-bottom:4px;" />
            <input type="text" value="${{isp.public_ip || ''}}" placeholder="Public IP" onchange="updatePlannedIspProps('${{isp.id}}', 'public_ip', this.value)" />
          </div>
          <div class="planner-input-group">
            <label>Bandwidth Down / Up (Mbps) &amp; Medium</label>
            <div style="display:flex; gap:6px; margin-bottom:4px;">
              <input type="number" style="flex:1;" value="${{isp.speed_down_mbps || 1000}}" onchange="updatePlannedIspProps('${{isp.id}}', 'speed_down_mbps', parseInt(this.value, 10))" />
              <input type="number" style="flex:1;" value="${{isp.speed_up_mbps || 1000}}" onchange="updatePlannedIspProps('${{isp.id}}', 'speed_up_mbps', parseInt(this.value, 10))" />
            </div>
            <input type="text" value="${{isp.medium || 'Fiber / Ethernet'}}" onchange="updatePlannedIspProps('${{isp.id}}', 'medium', this.value)" />
          </div>
          <div class="planner-input-group">
            <label>Allowed VLANs in Failover on ${{isp.wan_id}}</label>
            <div class="port-vlan-tagger">
              ${{TOPOLOGY.vlans.map(v => {{
                const ok = (isp.allowed_vlans || []).includes(v.vlan_id);
                return `<span class="vlan-cycle-btn ${{ok ? 'state-native' : 'state-blocked'}}" onclick="toggleIspAllowedVlan('${{isp.id}}', ${{v.vlan_id}})">${{ok ? '🌐' : '🚫'}} V${{v.vlan_id}}</span>`;
              }}).join('')}}
            </div>
          </div>
          <div style="margin-top:auto; padding-top:10px; border-top:1px solid var(--border); display:flex; justify-content:space-between; gap:6px;">
            <button class="btn-mini" style="border-color:#f59e0b; color:#fcd34d; font-weight:700;"
                    onclick="setSimulatedFailoverState('${{isp.role === 'primary' ? 'normal' : (isActive ? 'normal' : isp.id)}}')">
              ${{isActive ? '🟢 Active WAN' : '🚨 Simulate Failover'}}
            </button>
            ${{wan.isps.length > 1 ? `<button class="btn-mini" style="color:#f87171; border-color:#ef4444;" onclick="removePlannedIsp('${{isp.id}}')">Delete ISP</button>` : ''}}
          </div>
        `;
      }} else if (dev) {{
        const parentMac = (dev.uplink && dev.uplink.uplink_mac) || '';
        const otherDevs = TOPOLOGY.devices.filter(d => d.mac !== dev.mac).map(d =>
          `<option value="${{d.mac}}" ${{d.mac === parentMac ? 'selected' : ''}}>${{escapeHtml(d.name)}}</option>`
        ).join('');

        const parentDevObj = TOPOLOGY.devices.find(d => d.mac === parentMac);
        const hwMaxSpeed = Math.min(getDeviceMaxSpeedMbps(dev), parentDevObj ? getDeviceMaxSpeedMbps(parentDevObj) : 40000);
        const upSpeed = (dev.uplink && dev.uplink.speed) || hwMaxSpeed;
        const upMedia = (dev.uplink && dev.uplink.media) || (upSpeed >= 10000 ? 'SFP+ DAC Twinax (10G)' : (upSpeed >= 2500 ? 'Cat6A RJ45 (2.5GBASE-T)' : 'Cat6 RJ45 Copper (1000BASE-T)'));
        const upTp = (dev.uplink && dev.uplink.throughput_mbps !== undefined) ? dev.uplink.throughput_mbps : 450;

        panel.innerHTML = `
          <div style="border-bottom:1px solid var(--border); padding-bottom:8px;">
            <span style="font-size:10px; font-weight:800; color:#60a5fa; text-transform:uppercase;">Selected Infrastructure Node</span>
            <h4 style="font-size:14px; margin-top:2px;">${{dev.name}}</h4>
          </div>
          <div class="planner-input-group">
            <label>Hostname &amp; Mgmt IPv4</label>
            <div style="display:flex; gap:6px;">
              <input type="text" style="flex:1;" value="${{dev.name}}" onchange="updatePlannedDeviceProps('${{dev.mac}}', 'name', this.value)" />
              <input type="text" style="width:105px;" value="${{dev.ip}}" onchange="updatePlannedDeviceProps('${{dev.mac}}', 'ip', this.value)" />
            </div>
          </div>
          <div class="planner-input-group">
            <label>Failover Internet Access Policy Tier</label>
            <select onchange="updateEntityFailoverTier('${{dev.mac}}', true, this.value)">
              <option value="critical" ${{(dev.failover_tier || 'critical') === 'critical' ? 'selected' : ''}}>🟢 Critical — Always Allowed in All Failovers</option>
              <option value="standard" ${{dev.failover_tier === 'standard' ? 'selected' : ''}}>🟡 Standard — Secondary Broadband WAN2 Only</option>
              <option value="restricted" ${{dev.failover_tier === 'restricted' ? 'selected' : ''}}>🔴 Restricted — Blocked from Internet in Failover</option>
            </select>
          </div>
          <div class="planner-input-group">
            <label>Uplink Parent Device</label>
            <select onchange="updatePlannedDeviceUplink('${{dev.mac}}', this.value)">
              <option value="">None (Root Gateway)</option>
              ${{otherDevs}}
            </select>
          </div>
          ${{parentMac ? `
          <div class="planner-input-group">
            <label>Uplink Speed, Medium &amp; Throughput (HW Limit: ${{formatLinkSpeed(hwMaxSpeed)}})</label>
            <div style="display:flex; gap:4px; margin-bottom:4px;">
              <select style="flex:1;" onchange="updateDeviceUplinkLinkProps('${{dev.mac}}', 'speed', parseInt(this.value, 10))">
                <option value="100" ${{upSpeed === 100 ? 'selected' : ''}}>100 Mbps (FastE)</option>
                <option value="1000" ${{upSpeed === 1000 ? 'selected' : ''}} ${{1000 > hwMaxSpeed ? 'disabled' : ''}}>1 Gbps (GbE)</option>
                <option value="2500" ${{upSpeed === 2500 ? 'selected' : ''}} ${{2500 > hwMaxSpeed ? 'disabled' : ''}}>2.5 Gbps (2.5GbE)</option>
                <option value="10000" ${{upSpeed === 10000 ? 'selected' : ''}} ${{10000 > hwMaxSpeed ? 'disabled' : ''}}>10 Gbps (SFP+)</option>
                <option value="25000" ${{upSpeed === 25000 ? 'selected' : ''}} ${{25000 > hwMaxSpeed ? 'disabled' : ''}}>25 Gbps (SFP28)</option>
                <option value="40000" ${{upSpeed === 40000 ? 'selected' : ''}} ${{40000 > hwMaxSpeed ? 'disabled' : ''}}>40 Gbps (QSFP+)</option>
              </select>
              <input type="number" style="width:72px;" value="${{Math.round(upTp)}}" title="Throughput Mbps"
                     onchange="updateDeviceUplinkLinkProps('${{dev.mac}}', 'throughput_mbps', parseFloat(this.value || '0'))" />
            </div>
            <select onchange="updateDeviceUplinkLinkProps('${{dev.mac}}', 'media', this.value)">
              ${{buildMediumOptionsHtml(upMedia, hwMaxSpeed)}}
            </select>
          </div>` : ''}}
          <div class="planner-input-group">
            <label>Bulk Pre-VLAN All Ports on Device</label>
            <div style="display:flex; gap:6px;">
              <select id="bulk-dev-vlan" style="flex:1;">${{vlanOpts}}</select>
              <button class="btn-mini" onclick="bulkAssignDeviceNativeVlan('${{dev.mac}}')">Set Native</button>
            </div>
          </div>
          <div style="margin-top:auto; padding-top:10px; border-top:1px solid var(--border); display:flex; justify-content:space-between;">
            <span style="font-size:11px; color:var(--text-secondary);">${{dev.ports.length}} Ports Configured</span>
            <button class="btn-mini" style="color:#f87171; border-color:#ef4444;" onclick="removeNodeFromPlanner('${{dev.mac}}', 'device')">Delete Node</button>
          </div>
        `;
      }} else if (cl) {{
        const devOpts = TOPOLOGY.devices.map(d =>
          `<option value="${{d.mac}}" ${{d.mac === cl.parent_mac ? 'selected' : ''}}>${{d.name}}</option>`
        ).join('');
        const hypOpts = TOPOLOGY.clients.filter(h => h.node_type === 'hypervisor' && h.id !== cl.id).map(h =>
          `<option value="${{h.mac}}" ${{h.mac === cl.vm_host_mac ? 'selected' : ''}}>${{h.name}} (${{h.vswitch || 'vmbr0'}})</option>`
        ).join('');

        const isK8s = cl.node_type === 'k8s_control_plane' || cl.node_type === 'k8s_worker' || !!cl.k8s_cluster;
        const isHyp = cl.node_type === 'hypervisor';
        const clSpeed = Number(cl.speed || 1000);
        const clMed = cl.medium || 'Cat6 RJ45 Copper (1000BASE-T)';
        const clTp = Number(cl.throughput_mbps !== undefined ? cl.throughput_mbps : 50);

        panel.innerHTML = `
          <div style="border-bottom:1px solid var(--border); padding-bottom:8px;">
            <span style="font-size:10px; font-weight:800; color:#fbbf24; text-transform:uppercase;">Selected Host / VM / K8s Node</span>
            <h4 style="font-size:14px; margin-top:2px;">${{cl.name}}</h4>
          </div>
          <div class="planner-input-group">
            <label>Hostname &amp; Virtualization Role</label>
            <input type="text" value="${{cl.name}}" onchange="updatePlannedClientProps('${{cl.id}}', 'name', this.value)" style="margin-bottom:4px;" />
            <select onchange="updatePlannedClientProps('${{cl.id}}', 'node_type', this.value)">
              <option value="endpoint" ${{(!cl.node_type || cl.node_type === 'endpoint') ? 'selected' : ''}}>Standard Endpoint / Server</option>
              <option value="hypervisor" ${{cl.node_type === 'hypervisor' ? 'selected' : ''}}>Hypervisor Host (Proxmox / ESXi)</option>
              <option value="vm" ${{cl.node_type === 'vm' ? 'selected' : ''}}>Virtual Machine Guest</option>
              <option value="k8s_control_plane" ${{cl.node_type === 'k8s_control_plane' ? 'selected' : ''}}>Kubernetes Control Plane</option>
              <option value="k8s_worker" ${{cl.node_type === 'k8s_worker' ? 'selected' : ''}}>Kubernetes Worker Node</option>
            </select>
          </div>
          <div class="planner-input-group">
            <label>Failover Internet Access Tier</label>
            <select onchange="updateEntityFailoverTier('${{cl.id}}', false, this.value)">
              <option value="critical" ${{cl.failover_tier === 'critical' ? 'selected' : ''}}>🟢 Critical — Always Allowed in All Failovers (incl. LTE/Sat)</option>
              <option value="standard" ${{(!cl.failover_tier || cl.failover_tier === 'standard') ? 'selected' : ''}}>🟡 Standard — Allowed on Secondary Broadband WAN2 Only</option>
              <option value="restricted" ${{cl.failover_tier === 'restricted' ? 'selected' : ''}}>🔴 Restricted — Blocked from Internet in Any Failover</option>
            </select>
          </div>
          <div class="planner-input-group">
            <label>Pre-VLAN &amp; IPv4 Address</label>
            <div style="display:flex; gap:6px;">
              <select style="flex:1;" onchange="updatePlannedClientProps('${{cl.id}}', 'vlan_id', parseInt(this.value, 10))">
                ${{TOPOLOGY.vlans.map(v => `<option value="${{v.vlan_id}}" ${{v.vlan_id === cl.vlan_id ? 'selected' : ''}}>V${{v.vlan_id}} — ${{v.name}}</option>`).join('')}}
              </select>
              <input type="text" style="width:105px;" value="${{cl.ip}}" onchange="updatePlannedClientProps('${{cl.id}}', 'ip', this.value)" />
            </div>
          </div>
          <div class="planner-input-group">
            <label>Link Speed, Medium &amp; Throughput (Mbps)</label>
            <div style="display:flex; gap:4px; margin-bottom:4px;">
              <select style="flex:1;" onchange="updateClientLinkSpeedOrMedium('${{cl.id}}', 'speed', parseInt(this.value, 10))">
                <option value="100" ${{clSpeed === 100 ? 'selected' : ''}}>100 Mbps (FastE)</option>
                <option value="1000" ${{clSpeed === 1000 ? 'selected' : ''}}>1 Gbps (GbE)</option>
                <option value="2500" ${{clSpeed === 2500 ? 'selected' : ''}}>2.5 Gbps (2.5GbE)</option>
                <option value="10000" ${{clSpeed === 10000 ? 'selected' : ''}}>10 Gbps (SFP+ / VirtIO)</option>
                <option value="25000" ${{clSpeed === 25000 ? 'selected' : ''}}>25 Gbps (SFP28 / VirtIO)</option>
              </select>
              <input type="number" style="width:68px;" value="${{Math.round(clTp)}}" title="Throughput Mbps"
                     onchange="updateClientLinkSpeedOrMedium('${{cl.id}}', 'throughput_mbps', parseFloat(this.value || '0'))" />
            </div>
            <select onchange="updateClientLinkSpeedOrMedium('${{cl.id}}', 'medium', this.value)">
              ${{buildMediumOptionsHtml(clMed, 40000)}}
            </select>
          </div>
          ${{!isHyp ? `
          <div class="planner-input-group">
            <label>Hosted on Hypervisor (vSwitch)</label>
            <select onchange="updatePlannedClientProps('${{cl.id}}', 'vm_host_mac', this.value)">
              <option value="">Bare-Metal (Direct to Switch Port)</option>
              ${{hypOpts}}
            </select>
          </div>` : `
          <div class="planner-input-group">
            <label>Hypervisor Bridge / vSwitch</label>
            <input type="text" value="${{cl.vswitch || 'vmbr0 (802.1Q Trunk)'}}" onchange="updatePlannedClientProps('${{cl.id}}', 'vswitch', this.value)" />
          </div>`}}
          ${{isK8s ? `
          <div class="planner-input-group">
            <label>K8s Cluster / Pod CIDR / VIP</label>
            <div style="display:flex; gap:4px; margin-bottom:4px;">
              <input type="text" style="flex:1;" value="${{cl.k8s_cluster || 'prod-k8s-01'}}" placeholder="Cluster" onchange="updatePlannedClientProps('${{cl.id}}', 'k8s_cluster', this.value)" />
              <input type="text" style="width:95px;" value="${{cl.k8s_vip || ''}}" placeholder="VIP (opt)" onchange="updatePlannedClientProps('${{cl.id}}', 'k8s_vip', this.value)" />
            </div>
            <input type="text" value="${{cl.k8s_pod_cidr || '10.244.1.0/24'}}" placeholder="Pod CIDR" onchange="updatePlannedClientProps('${{cl.id}}', 'k8s_pod_cidr', this.value)" />
          </div>` : ''}}
          <div class="planner-input-group">
            <label>Physical Switch / AP &amp; Port</label>
            <div style="display:flex; gap:6px;">
              <select style="flex:1;" onchange="updatePlannedClientProps('${{cl.id}}', 'parent_mac', this.value)">${{devOpts}}</select>
              <input type="number" style="width:60px;" value="${{cl.parent_port || 1}}" min="1" max="52"
                     onchange="updatePlannedClientProps('${{cl.id}}', 'parent_port', parseInt(this.value, 10))" />
            </div>
          </div>
          <div style="margin-top:auto; padding-top:10px; border-top:1px solid var(--border); display:flex; justify-content:flex-end;">
            <button class="btn-mini" style="color:#f87171; border-color:#ef4444;" onclick="removeNodeFromPlanner('${{cl.id}}', 'client')">Delete Node</button>
          </div>
        `;
      }} else {{
        panel.innerHTML = `<p style="font-size:12px; color:var(--text-secondary);">Click any block on the Topology Planner canvas to pre-address its IP, assign its VLAN, or wire its uplink.</p>`;
      }}
    }}

    function updateMaxSupportedIsps(maxVal) {{
      const wan = ensureWanConfig();
      wan.max_supported_isps = Math.max(wan.isps.length, maxVal || 8);
      if (TOPOLOGY.metadata) TOPOLOGY.metadata.max_supported_isps = wan.max_supported_isps;
      renderAll();
    }}

    function quickDropPlannedIsp() {{
      const wan = ensureWanConfig();
      if (wan.isps.length >= wan.max_supported_isps) {{
        alert(`Maximum supported ISPs reached (${{wan.isps.length}} / ${{wan.max_supported_isps}} Max Supported ISPs). Increase Gateway Max Supported ISPs in Card 5 if needed.`);
        return;
      }}
      const nextNum = wan.isps.length + 1;
      const wanId = `WAN${{nextNum}}`;
      const ispId = `isp_wan${{nextNum}}_${{Date.now()}}`;
      const gw = TOPOLOGY.devices.find(d => d.role === 'gateway') || TOPOLOGY.devices[0];
      const allVlanIds = TOPOLOGY.vlans.map(v => v.vlan_id);
      const nonGuestVlans = TOPOLOGY.vlans.filter(v => !v.isolated).map(v => v.vlan_id);

      const newIsp = {{
        id: ispId,
        wan_id: wanId,
        name: `Planned-ISP-${{wanId}} (Failover Tier ${{nextNum - 1}})`,
        provider: `Carrier-${{wanId}}`,
        role: nextNum === 1 ? 'primary' : `failover_tier_${{nextNum - 1}}`,
        priority: nextNum,
        gateway_mac: gw ? gw.mac : '',
        gateway_port: 6 + nextNum,
        speed_down_mbps: 1000,
        speed_up_mbps: 200,
        medium: 'Fiber / 5G Multi-WAN Gateway',
        public_ip: `198.51.100.${{10 + nextNum}}`,
        gateway_ip: '198.51.100.1',
        latency_ms: 15 + nextNum * 3,
        loss_pct: 0.0,
        status: nextNum === 1 ? 'active' : 'standby',
        metered: nextNum >= 3,
        monthly_cap_gb: nextNum >= 3 ? 250 : null,
        sla_latency_threshold_ms: 120,
        sla_packet_loss_pct: 5.0,
        load_balance_weight: 0,
        failover_policy: `Failover Tier ${{nextNum - 1}} (Hot Standby)`,
        allowed_vlans: nonGuestVlans.length ? nonGuestVlans : allVlanIds,
        allowed_device_tiers: nextNum >= 3 ? ['critical'] : ['critical', 'standard']
      }};

      wan.isps.push(newIsp);
      Object.keys(layerNodePositions).forEach(k => {{
        const gwPos = (gw && layerNodePositions[k][gw.mac]) || {{ x: 640, y: 210 }};
        findNonOverlappingSpot(layerNodePositions[k], ispId, gwPos.x + (nextNum - 2) * 210, 65);
      }});
      savePositions();
      plannerSelectedEntityId = ispId;
      renderAll();
    }}

    function addPlannedIspFromForm() {{
      const wan = ensureWanConfig();
      if (wan.isps.length >= wan.max_supported_isps) {{
        alert(`Maximum supported ISPs reached (${{wan.isps.length}} / ${{wan.max_supported_isps}} Max Supported ISPs).`);
        return;
      }}
      const nextNum = wan.isps.length + 1;
      const name = (document.getElementById('plan-isp-name') && document.getElementById('plan-isp-name').value.trim()) || `ISP-WAN${{nextNum}}`;
      const wanId = (document.getElementById('plan-isp-wanid') && document.getElementById('plan-isp-wanid').value.trim()) || `WAN${{nextNum}}`;
      const gwPort = parseInt((document.getElementById('plan-isp-port') && document.getElementById('plan-isp-port').value) || String(6 + nextNum), 10);
      const down = parseInt((document.getElementById('plan-isp-down') && document.getElementById('plan-isp-down').value) || '500', 10);
      const up = parseInt((document.getElementById('plan-isp-up') && document.getElementById('plan-isp-up').value) || '100', 10);
      const med = (document.getElementById('plan-isp-med') && document.getElementById('plan-isp-med').value.trim()) || 'Fiber / Ethernet';
      const tierPol = (document.getElementById('plan-isp-tierpolicy') && document.getElementById('plan-isp-tierpolicy').value) || 'critical_standard';

      let allowedTiers = ['critical', 'standard'];
      let metered = false;
      if (tierPol === 'critical_only') {{
        allowedTiers = ['critical'];
        metered = true;
      }} else if (tierPol === 'all_tiers') {{
        allowedTiers = ['critical', 'standard', 'restricted'];
      }}

      const gw = TOPOLOGY.devices.find(d => d.role === 'gateway') || TOPOLOGY.devices[0];
      const allowedVlans = tierPol === 'critical_only'
        ? TOPOLOGY.vlans.filter(v => !v.isolated).map(v => v.vlan_id).slice(0, 2)
        : TOPOLOGY.vlans.filter(v => !v.isolated || tierPol === 'all_tiers').map(v => v.vlan_id);

      const ispId = `isp_${{wanId.toLowerCase()}}_${{Date.now()}}`;
      wan.isps.push({{
        id: ispId,
        wan_id: wanId,
        name: name,
        provider: name.split(' ')[0],
        role: nextNum === 1 ? 'primary' : `failover_tier_${{nextNum - 1}}`,
        priority: nextNum,
        gateway_mac: gw ? gw.mac : '',
        gateway_port: gwPort,
        speed_down_mbps: down,
        speed_up_mbps: up,
        medium: med,
        public_ip: `203.0.113.${{20 + nextNum}}`,
        gateway_ip: '203.0.113.1',
        latency_ms: metered ? 38 : 14,
        loss_pct: 0.0,
        status: nextNum === 1 ? 'active' : 'standby',
        metered: metered,
        monthly_cap_gb: metered ? 100 : null,
        sla_latency_threshold_ms: metered ? 180 : 95,
        sla_packet_loss_pct: metered ? 8.0 : 4.0,
        load_balance_weight: 0,
        failover_policy: metered ? `Failover Tier ${{nextNum - 1}} (Metered — Critical Only)` : `Failover Tier ${{nextNum - 1}} (Broadband Backup)`,
        allowed_vlans: allowedVlans.length ? allowedVlans : [1],
        allowed_device_tiers: allowedTiers
      }});

      Object.keys(layerNodePositions).forEach(k => {{
        const gwPos = (gw && layerNodePositions[k][gw.mac]) || {{ x: 640, y: 210 }};
        findNonOverlappingSpot(layerNodePositions[k], ispId, gwPos.x + (nextNum - 2) * 210, 65);
      }});
      savePositions();
      plannerSelectedEntityId = ispId;
      renderAll();
    }}

    function removePlannedIsp(ispId) {{
      const wan = ensureWanConfig();
      wan.isps = (wan.isps || []).filter(i => i.id !== ispId);
      if (wan.active_failover_state === ispId) {{
        wan.active_failover_state = 'normal';
      }}
      if (plannerSelectedEntityId === ispId) plannerSelectedEntityId = null;
      renderAll();
    }}

    function toggleIspAllowedVlan(ispId, vlanId) {{
      const wan = ensureWanConfig();
      const isp = (wan.isps || []).find(i => i.id === ispId);
      if (!isp) return;
      if (!Array.isArray(isp.allowed_vlans)) isp.allowed_vlans = [];
      if (isp.allowed_vlans.includes(vlanId)) {{
        isp.allowed_vlans = isp.allowed_vlans.filter(v => v !== vlanId);
      }} else {{
        isp.allowed_vlans.push(vlanId);
        isp.allowed_vlans.sort((a, b) => a - b);
      }}
      renderAll();
    }}

    function updateIspDeviceTierPolicy(ispId, presetVal) {{
      const wan = ensureWanConfig();
      const isp = (wan.isps || []).find(i => i.id === ispId);
      if (!isp) return;
      if (presetVal === 'critical_only') {{
        isp.allowed_device_tiers = ['critical'];
        isp.metered = true;
      }} else if (presetVal === 'critical_standard') {{
        isp.allowed_device_tiers = ['critical', 'standard'];
      }} else {{
        isp.allowed_device_tiers = ['critical', 'standard', 'restricted'];
      }}
      renderAll();
    }}

    function updateEntityFailoverTier(entityId, isDevice, newTier) {{
      if (isDevice) {{
        const dev = TOPOLOGY.devices.find(d => d.mac === entityId);
        if (dev) dev.failover_tier = newTier;
      }} else {{
        const cl = TOPOLOGY.clients.find(c => c.id === entityId);
        if (cl) cl.failover_tier = newTier;
      }}
      renderAll();
    }}

    function updatePlannedIspProps(ispId, field, val) {{
      const wan = ensureWanConfig();
      const isp = (wan.isps || []).find(i => i.id === ispId);
      if (!isp) return;
      isp[field] = val;
      renderAll();
    }}

    function updateDeviceUplinkLinkProps(mac, field, val) {{
      const dev = TOPOLOGY.devices.find(d => d.mac === mac);
      if (!dev || !dev.uplink) return;
      const parentDev = TOPOLOGY.devices.find(d => d.mac === (dev.uplink.uplink_mac || '').toLowerCase());
      if (field === 'speed') {{
        const hwMax = Math.min(getDeviceMaxSpeedMbps(dev), parentDev ? getDeviceMaxSpeedMbps(parentDev) : 40000);
        if (val > hwMax) {{
          alert(`Speed ${{val}} Mbps exceeds built-in hardware limit (${{hwMax}} Mbps). Clamping to ${{hwMax}} Mbps.`);
          val = hwMax;
        }}
      }}
      dev.uplink[field] = val;
      const parentPort = parentDev ? parentDev.ports.find(p => p.port_idx === dev.uplink.uplink_remote_port) : null;
      const localPort = dev.ports.find(p => p.port_idx === dev.uplink.port_idx);
      if (field === 'speed') {{
        if (parentPort) parentPort.speed = val;
        if (localPort) localPort.speed = val;
      }} else if (field === 'media') {{
        if (parentPort) parentPort.media = val;
        if (localPort) localPort.media = val;
      }} else if (field === 'throughput_mbps') {{
        if (parentPort) parentPort.throughput_mbps = val;
      }}
      renderAll();
    }}

    function updateClientLinkSpeedOrMedium(clId, field, val) {{
      const cl = TOPOLOGY.clients.find(c => c.id === clId);
      if (!cl) return;
      cl[field] = val;
      if (cl.is_wired && !cl.vm_host_mac && cl.parent_mac && cl.parent_port) {{
        const sw = TOPOLOGY.devices.find(d => d.mac === (cl.parent_mac || '').toLowerCase());
        const pt = sw ? sw.ports.find(p => p.port_idx === cl.parent_port) : null;
        if (pt) {{
          if (field === 'speed') {{
            pt.speed = val;
            pt.max_speed = Math.max(pt.max_speed || val, val);
          }} else if (field === 'medium') {{
            pt.media = val;
          }} else if (field === 'throughput_mbps') {{
            pt.throughput_mbps = val;
          }}
        }}
      }}
      renderAll();
    }}

    function updateLinkSpeedOrMedium(linkId, field, val) {{
      const link = TOPOLOGY.links.find(l => l.id === linkId);
      if (!link) return;
      if (link.kind === 'infrastructure') {{
        const dstDev = TOPOLOGY.devices.find(d => d.mac === link.target);
        if (dstDev && dstDev.uplink) {{
          updateDeviceUplinkLinkProps(dstDev.mac, field === 'medium' ? 'media' : field, val);
          return;
        }}
      }} else {{
        updateClientLinkSpeedOrMedium(link.target, field, val);
        return;
      }}
      renderAll();
    }}

    function autoUpgradeBottleneckedLink(linkId) {{
      const link = TOPOLOGY.links.find(l => l.id === linkId);
      if (!link) return;
      const newSpeed = (link.speed >= 10000 || (link.downstream_capacity_mbps || 0) > 10000) ? 25000 : 10000;
      const newMed = newSpeed >= 25000 ? 'SFP28 DAC / Fiber (25G)' : 'SFP+ DAC Twinax (10G)';

      if (link.kind === 'infrastructure') {{
        const dstDev = TOPOLOGY.devices.find(d => d.mac === link.target);
        if (dstDev && dstDev.uplink) {{
          dstDev.uplink.speed = newSpeed;
          dstDev.uplink.max_speed = newSpeed;
          dstDev.uplink.media = newMed;
          const parentDev = TOPOLOGY.devices.find(d => d.mac === link.source);
          const parentPort = parentDev ? parentDev.ports.find(p => p.port_idx === link.source_port) : null;
          const localPort = dstDev.ports.find(p => p.port_idx === link.target_port);
          if (parentPort) {{ parentPort.speed = newSpeed; parentPort.max_speed = newSpeed; parentPort.media = newMed; }}
          if (localPort) {{ localPort.speed = newSpeed; localPort.max_speed = newSpeed; localPort.media = newMed; }}
        }}
      }} else if (link.kind === 'vm_guest_link') {{
        // Upgrade the Hypervisor's physical switch trunk port to 10G/25G SFP+ so the VirtIO guest is no longer bottlenecked
        const hostCl = TOPOLOGY.clients.find(c => c.id === link.source);
        if (hostCl) {{
          hostCl.speed = newSpeed;
          hostCl.medium = newMed;
          const sw = TOPOLOGY.devices.find(d => d.mac === (hostCl.parent_mac || '').toLowerCase());
          const pt = sw ? sw.ports.find(p => p.port_idx === hostCl.parent_port) : null;
          if (pt) {{ pt.speed = newSpeed; pt.max_speed = newSpeed; pt.media = newMed; }}
        }}
      }} else {{
        const cl = TOPOLOGY.clients.find(c => c.id === link.target);
        if (cl) {{
          const targetSpd = cl.speed <= 100 ? 1000 : newSpeed;
          const targetMed = targetSpd === 1000 ? 'Cat6 RJ45 Copper (1000BASE-T)' : newMed;
          cl.speed = targetSpd;
          cl.medium = targetMed;
          const sw = TOPOLOGY.devices.find(d => d.mac === (cl.parent_mac || '').toLowerCase());
          const pt = sw ? sw.ports.find(p => p.port_idx === cl.parent_port) : null;
          if (pt) {{ pt.speed = targetSpd; pt.max_speed = Math.max(pt.max_speed || targetSpd, targetSpd); pt.media = targetMed; }}
        }}
      }}
      renderAll();
    }}

    function autoUpgradeAllBottlenecks() {{
      const bottleneckIds = TOPOLOGY.links.filter(l => l.is_bottleneck).map(l => l.id);
      bottleneckIds.forEach(id => autoUpgradeBottleneckedLink(id));
    }}

    function updatePlannedDeviceProps(mac, field, val) {{
      const dev = TOPOLOGY.devices.find(d => d.mac === mac);
      if (!dev) return;
      dev[field] = val;
      renderAll();
    }}

    function updatePlannedDeviceUplink(mac, parentMac) {{
      const dev = TOPOLOGY.devices.find(d => d.mac === mac);
      if (!dev) return;
      if (!parentMac) {{
        dev.uplink = {{}};
      }} else {{
        const parentDev = TOPOLOGY.devices.find(d => d.mac === parentMac.toLowerCase());
        const err = validateHardwareLink(parentDev, dev);
        if (err) {{
          alert(err);
          renderAll();
          return;
        }}
        const capSpeed = Math.min(getDeviceMaxSpeedMbps(dev), parentDev ? getDeviceMaxSpeedMbps(parentDev) : 10000);
        const isMesh = parentDev && parentDev.role === 'ap' && dev.role === 'ap';
        dev.uplink = {{
          uplink_mac: parentMac,
          uplink_remote_port: 1,
          port_idx: dev.ports.length || 1,
          speed: isMesh ? Math.min(capSpeed, 1200) : capSpeed,
          type: isMesh ? 'wireless' : 'wire'
        }};
      }}
      renderAll();
    }}

    function bulkAssignDeviceNativeVlan(mac) {{
      const dev = TOPOLOGY.devices.find(d => d.mac === mac);
      const sel = document.getElementById('bulk-dev-vlan');
      if (!dev || !sel) return;
      const vid = parseInt(sel.value, 10);
      const allVlanIds = TOPOLOGY.vlans.map(v => v.vlan_id);
      dev.ports.forEach(pt => {{
        if (pt.mode === 'wan') return;
        pt.native_vlan = vid;
        pt.tagged_vlans = allVlanIds.filter(v => v !== vid && !(pt.blocked_vlans || []).includes(v));
      }});
      renderAll();
    }}

    function updatePlannedClientProps(clId, field, val) {{
      const cl = TOPOLOGY.clients.find(c => c.id === clId);
      if (!cl) return;
      cl[field] = val;
      if (field === 'vlan_id') {{
        const vObj = getVlanById(val);
        cl.vlan_name = vObj.name;
        cl.vlan_color = vObj.color;
        cl.ip = nextAvailableIpInVlan(val);
      }}
      renderAll();
    }}

    function removeNodeFromPlanner(id, kind) {{
      if (kind === 'device') {{
        TOPOLOGY.devices = TOPOLOGY.devices.filter(d => d.mac !== id);
      }} else {{
        TOPOLOGY.clients = TOPOLOGY.clients.filter(c => c.id !== id);
      }}
      plannerSelectedEntityId = null;
      renderAll();
    }}

    /* Config Export & Spreadsheet Docs View */
    function buildExportSheetsData() {{
      const meta = TOPOLOGY.metadata || {{}};
      const vlans = TOPOLOGY.vlans || [];
      const devices = TOPOLOGY.devices || [];
      const clients = TOPOLOGY.clients || [];
      const wlans = TOPOLOGY.wlans || [];
      const wan = ensureWanConfig();
      const isps = wan.isps || [];

      const summaryRows = [
        ['Site', meta.site || 'default'],
        ['Controller Host', meta.host || ''],
        ['Generated At (UTC)', meta.generated_at || new Date().toISOString()],
        ['Total VLANs', String(vlans.length)],
        ['Total Infra Devices', String(devices.length)],
        ['Total Active Clients', String(clients.length)],
        ['Total Physical/Logical Links', String((TOPOLOGY.links || []).length)],
        ['Configured WAN ISPs', String(isps.length)],
      ];

      const vlanRows = vlans.map(v => [
        String(v.vlan_id ?? ''),
        v.name || '',
        v.subnet || '',
        v.purpose || '',
        v.dhcp_enabled ? 'Yes' : 'No',
        (v.dhcp_start && v.dhcp_stop) ? `${{v.dhcp_start}} - ${{v.dhcp_stop}}` : '',
        v.domain_name || '',
        v.isolated ? 'Yes' : 'No',
        v.igmp_snooping ? 'Yes' : 'No',
      ]);

      const deviceRows = devices.map(d => [
        d.name || '',
        d.model || '',
        d.type || '',
        d.ip || '',
        d.mac || '',
        d.version || '',
        d.state === 1 ? 'Online' : 'Offline/Planned',
        String((d.ports || []).length),
      ]);

      const portRows = [];
      devices.forEach(d => {{
        (d.ports || []).forEach(p => {{
          portRows.push([
            d.name || d.mac || '',
            d.model || '',
            String(p.port_idx ?? ''),
            p.name || '',
            p.enable === false ? 'Disabled' : (p.up ? 'Up' : 'Down'),
            p.speed ? `${{p.speed}} Mbps` : '',
            p.profile_name || '',
            p.native_vlan != null ? `VLAN ${{p.native_vlan}}` : '',
            (p.tagged_vlans || []).map(v => `V${{v}}`).join(', '),
            (p.blocked_vlans || []).map(v => `V${{v}}`).join(', '),
            p.poe_mode || '',
            p.connected_to || '',
          ]);
        }});
      }});

      const wlanRows = wlans.map(w => [
        w.name || '',
        w.security || '',
        w.vlan_id != null ? `VLAN ${{w.vlan_id}}` : '',
        w.network_name || '',
        w.enabled === false ? 'Disabled' : 'Enabled',
        w.wpa_mode || '',
      ]);

      const ispRows = isps.map(i => [
        i.wan_slot || i.wan_id || '',
        i.name || '',
        i.provider || '',
        i.role || '',
        i.policy_mode || '',
        String(i.speed_down_mbps || 0),
        String(i.speed_up_mbps || 0),
        i.public_ip || '',
        i.status || '',
        (i.allowed_vlans || []).map(v => `V${{v}}`).join(', '),
        (i.allowed_device_tiers || []).join(', '),
      ]);

      const clientRows = clients.map(c => [
        c.name || c.hostname || '',
        c.ip || '',
        c.mac || '',
        c.is_wired ? 'Wired' : 'Wireless',
        c.vlan_id != null ? `VLAN ${{c.vlan_id}} (${{c.vlan_name || ''}})` : '',
        c.uplink_device_name || c.sw_mac || c.ap_mac || '',
        c.uplink_port != null ? `Port ${{c.uplink_port}}` : (c.essid || ''),
        c.oui || '',
        c.device_tier || '',
      ]);

      const thirdPartyRows = (TOPOLOGY.third_party_gear || []).map(g => [
        g.name || '',
        g.vendor || '',
        g.detection_method || '',
        g.ip || '',
        g.mac || '',
        g.uplink_device_name || '',
        g.uplink_port != null ? `Port ${{g.uplink_port}}` : '',
        g.native_vlan != null ? `VLAN ${{g.native_vlan}}` : '',
        String(g.downstream_count || 1),
        g.notes || '',
      ]);

      const macRows = (TOPOLOGY.mac_inventory || []).map(m => [
        m.mac || '',
        m.category || '',
        m.name || '',
        m.ip || '',
        m.vendor || '',
        m.vlan_id != null ? `VLAN ${{m.vlan_id}} (${{m.vlan_name || ''}})` : (m.vlan_name || ''),
        m.uplink || '',
        m.status || '',
        m.last_seen || '',
      ]);

      const auditRows = (TOPOLOGY.network_audit || []).map(a => [
        (a.severity || 'info').toUpperCase(),
        a.category || '',
        a.title || '',
        a.detail || '',
      ]);

      const cableRows = (TOPOLOGY.links || [])
        .filter(l => l.kind !== 'vm_guest_link' && l.kind !== 'wireless_client' && !l.is_wireless)
        .map((l, idx) => [
          `RUN-${{String(idx + 1).padStart(3, '0')}}`,
          l.source_name || l.source || '',
          l.source_port != null ? `Port ${{l.source_port}}` : (l.source_port_name || ''),
          l.target_name || l.target || '',
          l.target_port != null ? `Port ${{l.target_port}}` : (l.target_port_name || ''),
          l.medium || 'Cat6 RJ45 Copper',
          l.speed ? `${{l.speed}} Mbps` : '',
          (l.allowed_vlans || []).map(v => `V${{v}}`).join(', '),
          l.is_bottleneck ? 'Bottleneck / Review' : 'OK',
        ]);

      const bomSummary = computeBomSummary();
      const bomRows = bomSummary.items.map(b => [
        b.model,
        b.role,
        String(b.qty),
        String(b.portsTotal),
        `${{b.poeBudgetW}} W`,
        `$${{b.unitPrice}}`,
        `$${{b.qty * b.unitPrice}}`,
      ]);

      return [
        {{
          key: 'Summary',
          title: 'Network Summary',
          headers: ['Property', 'Value'],
          rows: summaryRows,
        }},
        {{
          key: 'VLANs',
          title: 'VLANs & Subnets',
          headers: ['VLAN ID', 'Name', 'Subnet', 'Purpose', 'DHCP', 'DHCP Range', 'Domain', 'Isolated', 'IGMP Snooping'],
          rows: vlanRows,
        }},
        {{
          key: 'Devices',
          title: 'Infrastructure Devices',
          headers: ['Device Name', 'Model', 'Role', 'IP Address', 'MAC Address', 'Firmware', 'Status', 'Ports'],
          rows: deviceRows,
        }},
        {{
          key: 'Port_Matrix',
          title: 'Switch & Gateway Port Matrix',
          headers: ['Device', 'Model', 'Port #', 'Port Name', 'State', 'Speed', 'Port Profile', 'Native VLAN', 'Tagged VLANs', 'Blocked VLANs', 'PoE', 'Connected To'],
          rows: portRows,
        }},
        {{
          key: 'WLANs',
          title: 'Wireless SSIDs (WLANs)',
          headers: ['SSID Name', 'Security', 'VLAN', 'Network', 'Status', 'WPA Mode'],
          rows: wlanRows,
        }},
        {{
          key: 'WAN_ISPs',
          title: 'Multi-WAN / ISP Policies',
          headers: ['WAN Slot', 'ISP Name', 'Provider', 'Role', 'Policy Mode', 'Down (Mbps)', 'Up (Mbps)', 'Public IP', 'Status', 'Allowed VLANs', 'Allowed Tiers'],
          rows: ispRows,
        }},
        {{
          key: 'Clients',
          title: 'Active Clients',
          headers: ['Client Name', 'IP Address', 'MAC Address', 'Connection', 'VLAN', 'Uplink Device', 'Port / SSID', 'Vendor (OUI)', 'Tier'],
          rows: clientRows,
        }},
        {{
          key: '3rd_Party_Gear',
          title: 'Detected Non-Ubiquiti Networking Gear',
          headers: ['Name', 'Vendor / Type', 'Detection Method', 'IP Address', 'MAC Address', 'UniFi Uplink Device', 'UniFi Port', 'Native VLAN', 'Downstream MACs', 'Notes'],
          rows: thirdPartyRows,
        }},
        {{
          key: 'MAC_Address_Log',
          title: 'Network MAC Address Inventory',
          headers: ['MAC Address', 'Category', 'Name / Hostname', 'IP Address', 'Vendor / Model', 'VLAN', 'Uplink / SSID', 'Status', 'Last Seen'],
          rows: macRows,
        }},
        {{
          key: 'Network_Audit',
          title: 'Pre-Flight Network Audit & Conflict Checks',
          headers: ['Severity', 'Category', 'Finding', 'Details'],
          rows: auditRows,
        }},
        {{
          key: 'Cable_Schedule',
          title: 'Cable Run & Patch Schedule',
          headers: ['Run ID', 'Source Device', 'Source Port', 'Destination', 'Dest Port', 'Cable / Medium', 'Speed', 'VLANs', 'Status'],
          rows: cableRows,
        }},
        {{
          key: 'BOM_Budget',
          title: 'Bill of Materials (BOM) & Hardware Budget',
          headers: ['Model', 'Role', 'Qty', 'Total Ports', 'PoE Budget', 'Est. Unit ($)', 'Est. Subtotal ($)'],
          rows: bomRows,
        }},
      ];
    }}

    function csvEscapeCell(val) {{
      const s = String(val == null ? '' : val);
      if (s.includes(',') || s.includes('"') || s.includes('\\n')) {{
        return '"' + s.replace(/"/g, '""') + '"';
      }}
      return s;
    }}

    function xmlEscapeCell(val) {{
      return String(val == null ? '' : val)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }}

    function triggerFileDownload(filename, mimeType, content) {{
      const blob = new Blob([content], {{ type: mimeType }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    }}

    function downloadSectionCsv(sheetKey) {{
      const sheet = buildExportSheetsData().find(s => s.key === sheetKey);
      if (!sheet) return;
      const lines = [
        sheet.headers.map(csvEscapeCell).join(','),
        ...sheet.rows.map(r => r.map(csvEscapeCell).join(',')),
      ];
      const site = ((TOPOLOGY.metadata || {{}}).site || 'unifi').replace(/[^a-zA-Z0-9_-]/g, '_');
      triggerFileDownload(`${{site}}_${{sheet.key.toLowerCase()}}.csv`, 'text/csv;charset=utf-8;', lines.join('\\n'));
    }}

    function downloadCombinedCsv() {{
      const sheets = buildExportSheetsData();
      const lines = [];
      sheets.forEach((s, idx) => {{
        if (idx > 0) lines.push('');
        lines.push(csvEscapeCell(`=== ${{s.title}} ===`));
        lines.push(s.headers.map(csvEscapeCell).join(','));
        s.rows.forEach(r => lines.push(r.map(csvEscapeCell).join(',')));
      }});
      const site = ((TOPOLOGY.metadata || {{}}).site || 'unifi').replace(/[^a-zA-Z0-9_-]/g, '_');
      triggerFileDownload(`${{site}}_full_network_config.csv`, 'text/csv;charset=utf-8;', lines.join('\\n'));
    }}

    function downloadExcelWorkbook() {{
      const sheets = buildExportSheetsData();
      const wsXml = sheets.map(s => {{
        const headerRow = '<Row>' + s.headers.map(h => `<Cell ss:StyleID="hdr"><Data ss:Type="String">${{xmlEscapeCell(h)}}</Data></Cell>`).join('') + '</Row>';
        const dataRows = s.rows.map(r =>
          '<Row>' + r.map(c => `<Cell><Data ss:Type="String">${{xmlEscapeCell(c)}}</Data></Cell>`).join('') + '</Row>'
        ).join('');
        return `<Worksheet ss:Name="${{xmlEscapeCell(s.key.slice(0, 31))}}"><Table>${{headerRow}}${{dataRows}}</Table></Worksheet>`;
      }}).join('');

      const xml = '<?xml version="1.0"?>\\n'
        + '<?mso-application progid="Excel.Sheet"?>\\n'
        + '<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" '
        + 'xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">'
        + '<Styles><Style ss:ID="hdr"><Font ss:Bold="1" ss:Color="#FFFFFF"/><Interior ss:Color="#1E293B" ss:Pattern="Solid"/></Style></Styles>'
        + wsXml
        + '</Workbook>';

      const site = ((TOPOLOGY.metadata || {{}}).site || 'unifi').replace(/[^a-zA-Z0-9_-]/g, '_');
      triggerFileDownload(`${{site}}_full_network_config.xls`, 'application/vnd.ms-excel;charset=utf-8;', xml);
    }}

    function copySheetTsv(sheetKey) {{
      const sheet = buildExportSheetsData().find(s => s.key === sheetKey);
      if (!sheet) return;
      const tsv = [
        sheet.headers.join('\\t'),
        ...sheet.rows.map(r => r.map(c => String(c == null ? '' : c).replace(/[\\t\\n\\r]+/g, ' ')).join('\\t')),
      ].join('\\n');
      navigator.clipboard.writeText(tsv);
    }}

    function renderExportDocsView() {{
      const container = document.getElementById('export-container');
      if (!container) return;
      const sheets = buildExportSheetsData();

      let html = `
        <div class="export-toolbar">
          <div>
            <h2 style="font-size: 16px; color: var(--text-primary); margin-bottom: 4px;">&#x1F4CA; Full Network Configuration &amp; Documentation Export</h2>
            <div style="font-size: 12px; color: var(--text-secondary);">
              Review every VLAN, device, port mapping, SSID, WAN policy, and client in spreadsheet format or export for documentation.
            </div>
          </div>
          <div class="export-actions">
            <button class="btn-auth btn-apikey" onclick="downloadExcelWorkbook()">&#x1F4D7; Download Excel Workbook (.xls)</button>
            <button class="btn-auth btn-login" onclick="downloadCombinedCsv()">&#x1F4C4; Download Full CSV</button>
            <button class="btn-auth" onclick="window.print()">&#x1F5A8; Print / PDF</button>
          </div>
        </div>
      `;

      sheets.forEach(s => {{
        const headerHtml = s.headers.map(h => `<th>${{escapeHtml(h)}}</th>`).join('');
        const rowsHtml = s.rows.length
          ? s.rows.map(r => '<tr>' + r.map(c => `<td>${{escapeHtml(c)}}</td>`).join('') + '</tr>').join('')
          : `<tr><td colspan="${{s.headers.length}}" style="color: var(--text-muted); text-align: center;">No entries</td></tr>`;

        html += `
          <div class="sheet-card">
            <div class="sheet-card-header">
              <h3>${{escapeHtml(s.title)}} <span style="color: var(--text-muted); font-weight: 400; font-size: 12px;">(${{s.rows.length}} rows)</span></h3>
              <div style="display: flex; gap: 6px;">
                <button class="btn-mini" onclick="copySheetTsv('${{s.key}}')" title="Copy as tab-separated values to paste directly into Excel or Google Sheets">&#x1F4CB; Copy for Sheets</button>
                <button class="btn-mini" onclick="downloadSectionCsv('${{s.key}}')">&#x2B07; CSV</button>
              </div>
            </div>
            <div class="sheet-table-wrap">
              <table class="sheet-table">
                <thead><tr>${{headerHtml}}</tr></thead>
                <tbody>${{rowsHtml}}</tbody>
              </table>
            </div>
          </div>
        `;
      }});

      container.innerHTML = html;
    }}

    /* Approximate Network Capacity Calculator (UniFi Console Sizing) */
    const UNIFI_CONSOLE_SPECS = [
      {{ id: 'UX', name: 'UniFi Express (UX)', maxDevices: 5, maxClients: 60, idsMbps: 1000, maxHdCams: 0, protect: false }},
      {{ id: 'UCGULTRA', name: 'Cloud Gateway Ultra (UCG-Ultra)', maxDevices: 30, maxClients: 300, idsMbps: 1000, maxHdCams: 0, protect: false }},
      {{ id: 'UCGMAX', name: 'Cloud Gateway Max (UCG-Max)', maxDevices: 30, maxClients: 300, idsMbps: 1500, maxHdCams: 15, protect: true }},
      {{ id: 'UCGFIBER', name: 'Cloud Gateway Fiber (UCG-Fiber)', maxDevices: 50, maxClients: 500, idsMbps: 5000, maxHdCams: 15, protect: true }},
      {{ id: 'UCKG2P', name: 'Cloud Key Gen2+ (External Gateway)', maxDevices: 40, maxClients: 1000, idsMbps: 0, maxHdCams: 24, protect: true }},
      {{ id: 'UDMPRO', name: 'Dream Machine Pro (UDM-Pro)', maxDevices: 100, maxClients: 1000, idsMbps: 3500, maxHdCams: 24, protect: true }},
      {{ id: 'UDMSE', name: 'Dream Machine SE (UDM-SE)', maxDevices: 100, maxClients: 1000, idsMbps: 3500, maxHdCams: 24, protect: true }},
      {{ id: 'UDMPROMAX', name: 'Dream Machine Pro Max (UDM-Pro-Max)', maxDevices: 200, maxClients: 2000, idsMbps: 5000, maxHdCams: 50, protect: true }},
    ];

    let capState = {{
      consoleId: 'UDMPRO',
      switches: 2,
      aps: 4,
      clients: 80,
      camHd: 4,
      cam2k: 2,
      cam4k: 0,
      retentionDays: 14,
      idsIps: true,
    }};

    function loadCapacityFromTopology() {{
      const devs = TOPOLOGY.devices || [];
      const swCount = devs.filter(d => d.role === 'switch').length;
      const apCount = devs.filter(d => d.role === 'ap').length;
      const gw = devs.find(d => d.role === 'gateway');
      if (gw && gw.model) {{
        const m = gw.model.toUpperCase().replace(/[^A-Z0-9]/g, '');
        const found = UNIFI_CONSOLE_SPECS.find(c => c.id === m);
        if (found) capState.consoleId = found.id;
      }}
      capState.switches = swCount;
      capState.aps = apCount;
      capState.clients = (TOPOLOGY.clients || []).length;
      renderCapacityCalculator();
    }}

    function updateCapacityInput(field, val) {{
      if (field === 'consoleId') capState.consoleId = val;
      else if (field === 'idsIps') capState.idsIps = !!val;
      else capState[field] = Math.max(0, parseInt(val, 10) || 0);
      renderCapacityCalculator();
    }}

    function renderCapacityCalculator() {{
      const container = document.getElementById('capacity-container');
      if (!container) return;

      const spec = UNIFI_CONSOLE_SPECS.find(c => c.id === capState.consoleId) || UNIFI_CONSOLE_SPECS[5];
      const totalDevices = capState.switches + capState.aps;
      const hdEquivCams = capState.camHd + (capState.cam2k * 2) + (capState.cam4k * 3);
      const totalCams = capState.camHd + capState.cam2k + capState.cam4k;

      const devPct = spec.maxDevices > 0 ? Math.round((totalDevices / spec.maxDevices) * 100) : 100;
      const cliPct = spec.maxClients > 0 ? Math.round((capState.clients / spec.maxClients) * 100) : 100;
      const camPct = spec.maxHdCams > 0 ? Math.round((hdEquivCams / spec.maxHdCams) * 100) : (totalCams > 0 ? 100 : 0);
      const overallPct = Math.max(devPct, cliPct, camPct);

      const loadColor = overallPct > 90 ? '#ef4444' : (overallPct > 70 ? '#f59e0b' : '#10b981');
      const loadLabel = overallPct > 90 ? 'Over / Near Capacity' : (overallPct > 70 ? 'Moderate Load' : 'Optimal Headroom');

      // Protect storage calculation: HD ~1.5 Mbps, 2K ~4 Mbps, 4K ~8 Mbps
      const totalBitrateMbps = (capState.camHd * 1.5) + (capState.cam2k * 4) + (capState.cam4k * 8);
      const storageGbPerDay = (totalBitrateMbps * 86400) / (8 * 1000);
      const totalStorageTb = (storageGbPerDay * capState.retentionDays) / 1000;

      // Approximate PoE power budget (~13W per AP, ~7W per camera)
      const estPoeWatts = (capState.aps * 13) + (totalCams * 7);
      let poeSwitchRec = 'No PoE Switch Required';
      if (estPoeWatts > 0 && estPoeWatts <= 42) poeSwitchRec = 'USW-Lite-8-PoE (52W) / USW-Lite-16-PoE (45W)';
      else if (estPoeWatts <= 95) poeSwitchRec = 'USW-24-PoE (95W)';
      else if (estPoeWatts <= 400) poeSwitchRec = 'USW-Pro-24-PoE (400W) or USW-Pro-Max-24-PoE (400W)';
      else poeSwitchRec = 'USW-Pro-48-PoE (600W) or multiple PoE switches';

      // Clients per AP density check
      const clientsPerAp = capState.aps > 0 ? Math.round(capState.clients / capState.aps) : capState.clients;

      // Primary WAN speed vs IDS/IPS
      const activeIsp = getActiveWanIsp();
      const wanDown = activeIsp ? (activeIsp.speed_down_mbps || 0) : 0;
      const idsBottleneck = capState.idsIps && spec.idsMbps > 0 && wanDown > spec.idsMbps;

      // Recommended console
      const recConsole = UNIFI_CONSOLE_SPECS.find(c =>
        c.maxDevices >= totalDevices &&
        c.maxClients >= capState.clients &&
        (totalCams === 0 || (c.protect && c.maxHdCams >= hdEquivCams))
      );

      const consoleOptions = UNIFI_CONSOLE_SPECS.map(c =>
        `<option value="${{c.id}}" ${{c.id === capState.consoleId ? 'selected' : ''}}>${{escapeHtml(c.name)}}</option>`
      ).join('');

      container.innerHTML = `
        <div class="export-toolbar">
          <div>
            <h2 style="font-size: 16px; color: var(--text-primary); margin-bottom: 4px;">&#x1F9EE; Approximate UniFi Network Capacity Calculator</h2>
            <div style="font-size: 12px; color: var(--text-secondary);">
              Estimate UniFi Console load, client density, IDS/IPS throughput, Protect NVR storage, and PoE power budget.
            </div>
          </div>
          <div class="export-actions">
            <button class="btn-auth btn-login" onclick="loadCapacityFromTopology()">&#x1F4E5; Load Counts from Current Map</button>
          </div>
        </div>

        <div class="cap-grid">
          <!-- Inputs Card -->
          <div class="cap-card">
            <h3>1. Hardware &amp; Workload Inputs</h3>
            <div class="form-group">
              <label for="cap-console">Target UniFi Console / Gateway</label>
              <select id="cap-console" onchange="updateCapacityInput('consoleId', this.value)" style="width:100%; padding:8px; background:var(--bg-primary); color:var(--text-primary); border:1px solid var(--border); border-radius:6px;">
                ${{consoleOptions}}
              </select>
            </div>
            <div style="display:grid; grid-template-columns:1fr 1fr 1fr; gap:10px;">
              <div class="form-group">
                <label>Switches</label>
                <input type="number" min="0" value="${{capState.switches}}" onchange="updateCapacityInput('switches', this.value)" />
              </div>
              <div class="form-group">
                <label>Access Points</label>
                <input type="number" min="0" value="${{capState.aps}}" onchange="updateCapacityInput('aps', this.value)" />
              </div>
              <div class="form-group">
                <label>Total Clients</label>
                <input type="number" min="0" value="${{capState.clients}}" onchange="updateCapacityInput('clients', this.value)" />
              </div>
            </div>
            <div style="display:grid; grid-template-columns:1fr 1fr 1fr 1fr; gap:10px;">
              <div class="form-group">
                <label>HD Cams</label>
                <input type="number" min="0" value="${{capState.camHd}}" onchange="updateCapacityInput('camHd', this.value)" />
              </div>
              <div class="form-group">
                <label>2K Cams</label>
                <input type="number" min="0" value="${{capState.cam2k}}" onchange="updateCapacityInput('cam2k', this.value)" />
              </div>
              <div class="form-group">
                <label>4K Cams</label>
                <input type="number" min="0" value="${{capState.cam4k}}" onchange="updateCapacityInput('cam4k', this.value)" />
              </div>
              <div class="form-group">
                <label>Retention (d)</label>
                <input type="number" min="1" value="${{capState.retentionDays}}" onchange="updateCapacityInput('retentionDays', this.value)" />
              </div>
            </div>
            <label style="display:flex; align-items:center; gap:8px; font-size:12px; color:var(--text-secondary); cursor:pointer;">
              <input type="checkbox" ${{capState.idsIps ? 'checked' : ''}} onchange="updateCapacityInput('idsIps', this.checked)" />
              IDS / IPS Threat Management Enabled
            </label>
          </div>

          <!-- Capacity Gauges Card -->
          <div class="cap-card">
            <h3>2. Estimated Console Resource Load &mdash; <span style="color:${{loadColor}}">${{loadLabel}} (${{overallPct}}%)</span></h3>

            <div style="margin-bottom: 12px;">
              <div style="display:flex; justify-content:space-between; font-size:12px;">
                <span>Managed UniFi Devices (Switches + APs)</span>
                <strong>${{totalDevices}} / ${{spec.maxDevices}} (${{devPct}}%)</strong>
              </div>
              <div class="cap-meter"><div class="cap-meter-fill" style="width:${{Math.min(100, devPct)}}%; background:${{devPct > 90 ? '#ef4444' : (devPct > 70 ? '#f59e0b' : '#3b82f6')}};"></div></div>
            </div>

            <div style="margin-bottom: 12px;">
              <div style="display:flex; justify-content:space-between; font-size:12px;">
                <span>Connected Clients</span>
                <strong>${{capState.clients}} / ${{spec.maxClients}} (${{cliPct}}%)</strong>
              </div>
              <div class="cap-meter"><div class="cap-meter-fill" style="width:${{Math.min(100, cliPct)}}%; background:${{cliPct > 90 ? '#ef4444' : (cliPct > 70 ? '#f59e0b' : '#10b981')}};"></div></div>
              <div style="font-size:11px; color:${{clientsPerAp > 50 ? '#fca5a5' : 'var(--text-secondary)'}};">
                Avg density: <strong>${{clientsPerAp}}</strong> clients/AP ${{capState.aps > 0 && clientsPerAp > 50 ? '(Consider adding more APs)' : ''}}
              </div>
            </div>

            <div style="margin-bottom: 12px;">
              <div style="display:flex; justify-content:space-between; font-size:12px;">
                <span>UniFi Protect Camera Load (HD Equivalent: ${{hdEquivCams}})</span>
                <strong>${{spec.protect ? `${{hdEquivCams}} / ${{spec.maxHdCams}} (${{camPct}}%)` : 'Not Supported on Console'}}</strong>
              </div>
              <div class="cap-meter"><div class="cap-meter-fill" style="width:${{Math.min(100, camPct)}}%; background:${{camPct > 90 ? '#ef4444' : '#8b5cf6'}};"></div></div>
            </div>
          </div>
        </div>

        <!-- Summary & Recommendations -->
        <div class="cap-grid">
          <div class="cap-card">
            <h3>3. Throughput, Protect Storage &amp; PoE Budget</h3>
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px; font-size:12px;">
              <div style="background:var(--bg-primary); padding:10px; border-radius:8px; border:1px solid var(--border);">
                <div style="color:var(--text-secondary); font-size:11px;">IDS/IPS Max Throughput</div>
                <div style="font-size:16px; font-weight:700; margin-top:2px;">${{spec.idsMbps ? (spec.idsMbps >= 1000 ? (spec.idsMbps / 1000) + ' Gbps' : spec.idsMbps + ' Mbps') : 'External Gateway'}}</div>
                ${{idsBottleneck ? `<div style="color:#fca5a5; font-size:10.5px; margin-top:3px;">&#x26A0; Below WAN1 speed (${{wanDown}} Mbps)</div>` : ''}}
              </div>
              <div style="background:var(--bg-primary); padding:10px; border-radius:8px; border:1px solid var(--border);">
                <div style="color:var(--text-secondary); font-size:11px;">Protect NVR Storage (${{capState.retentionDays}}d)</div>
                <div style="font-size:16px; font-weight:700; margin-top:2px;">${{totalStorageTb.toFixed(2)}} TB</div>
                <div style="color:var(--text-secondary); font-size:10.5px; margin-top:3px;">~${{totalBitrateMbps.toFixed(1)}} Mbps continuous</div>
              </div>
              <div style="background:var(--bg-primary); padding:10px; border-radius:8px; border:1px solid var(--border); grid-column: span 2;">
                <div style="color:var(--text-secondary); font-size:11px;">Estimated PoE Power Budget</div>
                <div style="font-size:16px; font-weight:700; margin-top:2px;">~${{estPoeWatts}} W <span style="font-size:11px; font-weight:400; color:var(--text-secondary);">(${{capState.aps}} APs + ${{totalCams}} Cameras)</span></div>
                <div style="color:#93c5fd; font-size:11px; margin-top:3px;">Suggested Switch Tier: ${{poeSwitchRec}}</div>
              </div>
            </div>
          </div>

          <div class="cap-card">
            <h3>4. Console Sizing Recommendation</h3>
            <div style="font-size:13px; line-height:1.55; color:var(--text-secondary);">
              ${{recConsole
                ? `<div>Recommended minimum console for this workload:</div>
                   <div style="font-size:16px; font-weight:700; color:#10b981; margin:6px 0;">${{escapeHtml(recConsole.name)}}</div>
                   <div>Supports up to <strong>${{recConsole.maxDevices}}</strong> UniFi devices, <strong>${{recConsole.maxClients}}</strong> clients${{recConsole.protect ? `, and <strong>${{recConsole.maxHdCams}}</strong> HD-equivalent cameras` : ''}}.</div>`
                : `<div style="color:#fca5a5; font-weight:700;">Workload exceeds a single UniFi Console's recommended limits.</div>
                   <div style="margin-top:4px;">Consider offloading Protect to a dedicated <strong>UNVR / UNVR-Pro</strong> or using a <strong>UDM-Pro-Max / Cloud Key Enterprise</strong>.</div>`}}
            </div>
          </div>
        </div>
      `;
    }}

    /* UniFi Design Center: Floorplan & WiFi/Camera Coverage, Rack Elevation, and BOM */
    const UNIFI_MODEL_CATALOG = {{
      // Routers / Gateways
      UDMPRO: {{ cat: 'gateway', label: 'UDM-Pro (10G SFP+)', role: 'gateway', u: 1, ports: 11, maxSpeed: 10000, poeBudget: 0, price: 379 }},
      UDMPROMAX: {{ cat: 'gateway', label: 'UDM-Pro-Max (10G SFP+)', role: 'gateway', u: 1, ports: 11, maxSpeed: 10000, poeBudget: 0, price: 599 }},
      UDMSE: {{ cat: 'gateway', label: 'UDM-SE (10G SFP+ / PoE)', role: 'gateway', u: 1, ports: 11, maxSpeed: 10000, poeBudget: 180, price: 499 }},
      UDM: {{ cat: 'gateway', label: 'UDM (Base)', role: 'gateway', u: 0, ports: 5, maxSpeed: 1000, poeBudget: 0, price: 299 }},
      UDR: {{ cat: 'gateway', label: 'UniFi Dream Router (UDR)', role: 'gateway', u: 0, ports: 5, maxSpeed: 1000, poeBudget: 32, price: 199 }},
      UDW: {{ cat: 'gateway', label: 'UniFi Dream Wall (UDW)', role: 'gateway', u: 0, ports: 18, maxSpeed: 10000, poeBudget: 420, price: 999 }},
      UCGULTRA: {{ cat: 'gateway', label: 'UCG-Ultra (2.5G WAN / 1G LAN)', role: 'gateway', u: 0, ports: 5, maxSpeed: 2500, poeBudget: 0, price: 129 }},
      UCGMAX: {{ cat: 'gateway', label: 'UCG-Max (2.5G)', role: 'gateway', u: 0, ports: 5, maxSpeed: 2500, poeBudget: 0, price: 199 }},
      UCGFIBER: {{ cat: 'gateway', label: 'UCG-Fiber (10G SFP+ / 2.5G)', role: 'gateway', u: 0, ports: 7, maxSpeed: 10000, poeBudget: 30, price: 279 }},
      UX: {{ cat: 'gateway', label: 'UniFi Express (UX)', role: 'gateway', u: 0, ports: 2, maxSpeed: 1000, poeBudget: 0, price: 149 }},
      UXGPRO: {{ cat: 'gateway', label: 'UXG-Pro (10G SFP+)', role: 'gateway', u: 1, ports: 4, maxSpeed: 10000, poeBudget: 0, price: 499 }},
      UXGMAX: {{ cat: 'gateway', label: 'UXG-Max (2.5G)', role: 'gateway', u: 0, ports: 5, maxSpeed: 2500, poeBudget: 0, price: 199 }},
      UXGLITE: {{ cat: 'gateway', label: 'UXG-Lite (1G)', role: 'gateway', u: 0, ports: 2, maxSpeed: 1000, poeBudget: 0, price: 129 }},
      UXGENT: {{ cat: 'gateway', label: 'UXG-Enterprise (25G SFP28)', role: 'gateway', u: 1, ports: 4, maxSpeed: 25000, poeBudget: 0, price: 1999 }},
      EFG: {{ cat: 'gateway', label: 'Enterprise Fortress Gateway (25G)', role: 'gateway', u: 1, ports: 6, maxSpeed: 25000, poeBudget: 0, price: 1999 }},
      USG: {{ cat: 'gateway', label: 'USG-3P (Legacy 1G)', role: 'gateway', u: 0, ports: 3, maxSpeed: 1000, poeBudget: 0, price: 139 }},
      USGPRO4: {{ cat: 'gateway', label: 'USG-Pro-4 (Legacy 1G)', role: 'gateway', u: 1, ports: 4, maxSpeed: 1000, poeBudget: 0, price: 344 }},
      // Switches
      USWFLEXMINI: {{ cat: 'switch', label: 'USW-Flex-Mini (5p 1G)', role: 'switch', u: 0, ports: 5, maxSpeed: 1000, poeBudget: 0, price: 29 }},
      USWFLEXMINI25G: {{ cat: 'switch', label: 'USW-Flex-Mini-2.5G (5p 2.5G)', role: 'switch', u: 0, ports: 5, maxSpeed: 2500, poeBudget: 0, price: 49 }},
      USWFLEX: {{ cat: 'switch', label: 'USW-Flex (5p 1G PoE)', role: 'switch', u: 0, ports: 5, maxSpeed: 1000, poeBudget: 46, price: 99 }},
      USWFLEX25G8P: {{ cat: 'switch', label: 'USW-Flex-2.5G-8-PoE (9p 2.5G/10G)', role: 'switch', u: 0, ports: 9, maxSpeed: 10000, poeBudget: 196, price: 199 }},
      USWULTRA: {{ cat: 'switch', label: 'USW-Ultra (8p 1G PoE)', role: 'switch', u: 0, ports: 8, maxSpeed: 1000, poeBudget: 202, price: 129 }},
      USWLITE8P: {{ cat: 'switch', label: 'USW-Lite-8-PoE (8p 1G)', role: 'switch', u: 0, ports: 8, maxSpeed: 1000, poeBudget: 52, price: 109 }},
      USWLITE16P: {{ cat: 'switch', label: 'USW-Lite-16-PoE (16p 1G)', role: 'switch', u: 0, ports: 16, maxSpeed: 1000, poeBudget: 45, price: 199 }},
      US8P60: {{ cat: 'switch', label: 'US-8-60W (8p 1G PoE)', role: 'switch', u: 0, ports: 8, maxSpeed: 1000, poeBudget: 42, price: 109 }},
      USW16P: {{ cat: 'switch', label: 'USW-16-PoE (18p 1G)', role: 'switch', u: 1, ports: 18, maxSpeed: 1000, poeBudget: 42, price: 299 }},
      USW24: {{ cat: 'switch', label: 'USW-24 (26p 1G)', role: 'switch', u: 1, ports: 26, maxSpeed: 1000, poeBudget: 0, price: 225 }},
      USW24P: {{ cat: 'switch', label: 'USW-24-PoE (26p 1G)', role: 'switch', u: 1, ports: 26, maxSpeed: 1000, poeBudget: 95, price: 379 }},
      USW48: {{ cat: 'switch', label: 'USW-48 (52p 1G)', role: 'switch', u: 1, ports: 52, maxSpeed: 1000, poeBudget: 0, price: 499 }},
      USW48P: {{ cat: 'switch', label: 'USW-48-PoE (52p 1G)', role: 'switch', u: 1, ports: 52, maxSpeed: 1000, poeBudget: 195, price: 589 }},
      USWPRO8P: {{ cat: 'switch', label: 'USW-Pro-8-PoE (10p 1G/10G)', role: 'switch', u: 0, ports: 10, maxSpeed: 10000, poeBudget: 120, price: 349 }},
      USWPRO24: {{ cat: 'switch', label: 'USW-Pro-24 (26p 1G/10G)', role: 'switch', u: 1, ports: 26, maxSpeed: 10000, poeBudget: 0, price: 399 }},
      USL24P: {{ cat: 'switch', label: 'USW-Pro-24-PoE (26p 1G/10G)', role: 'switch', u: 1, ports: 26, maxSpeed: 10000, poeBudget: 400, price: 699 }},
      USL48P: {{ cat: 'switch', label: 'USW-Pro-48-PoE (52p 1G/10G)', role: 'switch', u: 1, ports: 52, maxSpeed: 10000, poeBudget: 600, price: 1099 }},
      USWPROMAX16: {{ cat: 'switch', label: 'USW-Pro-Max-16 (18p 2.5G/10G)', role: 'switch', u: 1, ports: 18, maxSpeed: 10000, poeBudget: 0, price: 279 }},
      USWPROMAX16P: {{ cat: 'switch', label: 'USW-Pro-Max-16-PoE (18p 2.5G/10G)', role: 'switch', u: 1, ports: 18, maxSpeed: 10000, poeBudget: 180, price: 399 }},
      USWPROMAX24: {{ cat: 'switch', label: 'USW-Pro-Max-24 (26p 2.5G/10G)', role: 'switch', u: 1, ports: 26, maxSpeed: 10000, poeBudget: 0, price: 449 }},
      USWPROMAX24P: {{ cat: 'switch', label: 'USW-Pro-Max-24-PoE (26p 2.5G/10G)', role: 'switch', u: 1, ports: 26, maxSpeed: 10000, poeBudget: 400, price: 799 }},
      USWPROMAX48P: {{ cat: 'switch', label: 'USW-Pro-Max-48-PoE (52p 2.5G/10G)', role: 'switch', u: 1, ports: 52, maxSpeed: 10000, poeBudget: 720, price: 1299 }},
      USL8LP: {{ cat: 'switch', label: 'USW-Enterprise-8-PoE (10p 2.5G/10G)', role: 'switch', u: 0, ports: 10, maxSpeed: 10000, poeBudget: 120, price: 479 }},
      USWENT24P: {{ cat: 'switch', label: 'USW-Enterprise-24-PoE (26p 2.5G/10G)', role: 'switch', u: 1, ports: 26, maxSpeed: 10000, poeBudget: 400, price: 799 }},
      USWENT48P: {{ cat: 'switch', label: 'USW-Enterprise-48-PoE (52p 2.5G/25G)', role: 'switch', u: 1, ports: 52, maxSpeed: 25000, poeBudget: 720, price: 1599 }},
      USWAGG: {{ cat: 'switch', label: 'USW-Aggregation (8p 10G SFP+)', role: 'switch', u: 1, ports: 8, maxSpeed: 10000, poeBudget: 0, price: 269 }},
      USWPROAGG: {{ cat: 'switch', label: 'USW-Pro-Aggregation (32p 10G/25G)', role: 'switch', u: 1, ports: 32, maxSpeed: 25000, poeBudget: 0, price: 899 }},
      USWENTXG24: {{ cat: 'switch', label: 'USW-EnterpriseXG-24 (26p 10G/25G)', role: 'switch', u: 1, ports: 26, maxSpeed: 25000, poeBudget: 0, price: 1299 }},
      // Access Points
      U7PRO: {{ cat: 'ap', label: 'U7-Pro (WiFi 7 / 2.5G)', role: 'ap', u: 0, ports: 1, maxSpeed: 2500, poeBudget: 0, poeDraw: 21, price: 189 }},
      U7PROMAX: {{ cat: 'ap', label: 'U7-Pro-Max (WiFi 7 / 2.5G)', role: 'ap', u: 0, ports: 1, maxSpeed: 2500, poeBudget: 0, poeDraw: 25, price: 279 }},
      U7PROWALL: {{ cat: 'ap', label: 'U7-Pro-Wall (WiFi 7 / 2.5G)', role: 'ap', u: 0, ports: 1, maxSpeed: 2500, poeBudget: 0, poeDraw: 22, price: 199 }},
      U7OUTDOOR: {{ cat: 'ap', label: 'U7-Outdoor (WiFi 7 / 2.5G)', role: 'ap', u: 0, ports: 1, maxSpeed: 2500, poeBudget: 0, poeDraw: 19, price: 199 }},
      U6ENT: {{ cat: 'ap', label: 'U6-Enterprise (WiFi 6E / 2.5G)', role: 'ap', u: 0, ports: 1, maxSpeed: 2500, poeBudget: 0, poeDraw: 22, price: 279 }},
      U6ENTIW: {{ cat: 'ap', label: 'U6-Enterprise-IW (WiFi 6E / 2.5G)', role: 'ap', u: 0, ports: 5, maxSpeed: 2500, poeBudget: 15, poeDraw: 21, price: 299 }},
      U6PRO: {{ cat: 'ap', label: 'U6-Pro (WiFi 6 / 1G)', role: 'ap', u: 0, ports: 1, maxSpeed: 1000, poeBudget: 0, poeDraw: 13, price: 159 }},
      U6LR: {{ cat: 'ap', label: 'U6-LR (WiFi 6 / 1G)', role: 'ap', u: 0, ports: 1, maxSpeed: 1000, poeBudget: 0, poeDraw: 18, price: 179 }},
      U6LITE: {{ cat: 'ap', label: 'U6-Lite (WiFi 6 / 1G)', role: 'ap', u: 0, ports: 1, maxSpeed: 1000, poeBudget: 0, poeDraw: 12, price: 99 }},
      U6PLUS: {{ cat: 'ap', label: 'U6+ (WiFi 6 / 1G)', role: 'ap', u: 0, ports: 1, maxSpeed: 1000, poeBudget: 0, poeDraw: 9, price: 129 }},
      U6MESH: {{ cat: 'ap', label: 'U6-Mesh (WiFi 6 / 1G)', role: 'ap', u: 0, ports: 1, maxSpeed: 1000, poeBudget: 0, poeDraw: 11, price: 179 }},
      U6IW: {{ cat: 'ap', label: 'U6-In-Wall (WiFi 6 / 1G)', role: 'ap', u: 0, ports: 5, maxSpeed: 1000, poeBudget: 15, poeDraw: 14, price: 179 }},
      UAPACPRO: {{ cat: 'ap', label: 'UAP-AC-Pro (WiFi 5 / 1G)', role: 'ap', u: 0, ports: 2, maxSpeed: 1000, poeBudget: 0, poeDraw: 9, price: 149 }},
      UAPACLITE: {{ cat: 'ap', label: 'UAP-AC-Lite (WiFi 5 / 1G)', role: 'ap', u: 0, ports: 1, maxSpeed: 1000, poeBudget: 0, poeDraw: 6, price: 89 }},
      // Misc / Shadow Gateways / NVR / Power
      SHADOWUDMPRO: {{ cat: 'misc', label: 'Shadow Gateway (UDM-Pro HA)', role: 'gateway', u: 1, ports: 11, maxSpeed: 10000, poeBudget: 0, price: 379 }},
      SHADOWUDMPROMAX: {{ cat: 'misc', label: 'Shadow Gateway (UDM-Pro-Max HA)', role: 'gateway', u: 1, ports: 11, maxSpeed: 10000, poeBudget: 0, price: 599 }},
      SHADOWEFG: {{ cat: 'misc', label: 'Shadow Gateway (EFG HA)', role: 'gateway', u: 1, ports: 6, maxSpeed: 25000, poeBudget: 0, price: 1999 }},
      ULTEPRO: {{ cat: 'misc', label: 'U-LTE-Pro (Cellular Failover)', role: 'switch', u: 0, ports: 2, maxSpeed: 1000, poeBudget: 0, price: 299 }},
      UNVR: {{ cat: 'misc', label: 'UniFi NVR (UNVR 4-Bay)', role: 'switch', u: 1, ports: 2, maxSpeed: 10000, poeBudget: 0, price: 299 }},
      UNVRPRO: {{ cat: 'misc', label: 'UniFi NVR Pro (7-Bay)', role: 'switch', u: 2, ports: 2, maxSpeed: 10000, poeBudget: 0, price: 499 }},
      UCKG2P: {{ cat: 'misc', label: 'Cloud Key Gen2+ (UCK-G2-Plus)', role: 'switch', u: 0, ports: 1, maxSpeed: 1000, poeBudget: 0, price: 199 }},
      USPRPS: {{ cat: 'misc', label: 'USP-RPS (Redundant Power)', role: 'switch', u: 1, ports: 1, maxSpeed: 1000, poeBudget: 0, price: 399 }},
      PATCH24: {{ cat: 'misc', label: '24-Port Rack Patch Panel', role: 'accessory', u: 1, ports: 24, maxSpeed: 10000, poeBudget: 0, price: 29 }},
      UPS2U: {{ cat: 'misc', label: 'SmartPower UPS 2U', role: 'power', u: 2, ports: 0, maxSpeed: 1000, poeBudget: 0, price: 399 }},
    }};

    let designState = {{
      subTab: 'floorplan', // 'floorplan' | 'rack' | 'bom'
      bgDataUrl: '',
      band: '5G', // '2.4G' | '5G' | '6G'
      scaleFtPer100Px: 20,
      items: [], // {{ id, kind: 'ap'|'cam', name, x, y, angle }}
      selectedId: null,
      rackItems: null, // lazy-seeded from TOPOLOGY.devices
    }};

    function computeBomSummary() {{
      const counts = {{}};
      let totalPortsAvailable = 0;
      let totalPortsUsed = 0;
      let totalPoeBudgetW = 0;
      let totalPoeDrawW = 0;

      (TOPOLOGY.devices || []).forEach(d => {{
        const model = (d.model || 'UNIFI-DEV').toUpperCase().replace(/[^A-Z0-9]/g, '');
        const spec = UNIFI_MODEL_CATALOG[model] || {{ role: d.role || 'device', u: 1, ports: (d.ports || []).length, poeBudget: 0, poeDraw: d.role === 'ap' ? 13 : 0, price: 199 }};
        if (!counts[model]) {{
          counts[model] = {{ model: d.model || model, role: d.role || spec.role, qty: 0, portsTotal: 0, poeBudgetW: 0, unitPrice: spec.price }};
        }}
        const pCount = (d.ports || []).length || spec.ports;
        const pUsed = (d.ports || []).filter(p => p.up).length;
        counts[model].qty += 1;
        counts[model].portsTotal += pCount;
        counts[model].poeBudgetW += spec.poeBudget;
        totalPortsAvailable += pCount;
        totalPortsUsed += pUsed;
        totalPoeBudgetW += spec.poeBudget;
        totalPoeDrawW += spec.poeDraw || 0;
      }});

      const items = Object.values(counts);
      const totalCost = items.reduce((acc, i) => acc + (i.qty * i.unitPrice), 0);
      return {{ items, totalPortsAvailable, totalPortsUsed, totalPoeBudgetW, totalPoeDrawW, totalCost }};
    }}

    function ensureRackItems() {{
      if (designState.rackItems !== null) return designState.rackItems;
      const list = [];
      (TOPOLOGY.devices || []).forEach(d => {{
        if (d.role === 'gateway' || d.role === 'switch') {{
          const m = (d.model || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
          const spec = UNIFI_MODEL_CATALOG[m] || {{ u: 1 }};
          if (spec.u > 0) {{
            list.push({{ id: d.mac || d.name, name: d.name, model: d.model || d.role, role: d.role, u: spec.u }});
          }}
        }}
      }});
      designState.rackItems = list;
      return list;
    }}

    function switchDesignSubTab(tab) {{
      designState.subTab = tab;
      renderDesignCenter();
    }}

    function uploadFloorplanBg(evt) {{
      const file = evt.target.files && evt.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = e => {{
        designState.bgDataUrl = e.target.result;
        renderDesignCenter();
      }};
      reader.readAsDataURL(file);
    }}

    function loadFloorplanFromTopology() {{
      const aps = (TOPOLOGY.devices || []).filter(d => d.role === 'ap');
      const cams = (TOPOLOGY.clients || []).filter(c => (c.name || '').toLowerCase().includes('cam') || c.vlan_id === 40);
      const items = [];
      aps.forEach((ap, idx) => {{
        items.push({{ id: ap.mac || `ap_${{idx}}`, kind: 'ap', name: ap.name, x: 160 + (idx % 4) * 180, y: 150 + Math.floor(idx / 4) * 160, angle: 0 }});
      }});
      cams.forEach((cam, idx) => {{
        items.push({{ id: cam.mac || `cam_${{idx}}`, kind: 'cam', name: cam.name, x: 120 + (idx % 5) * 150, y: 360, angle: 45 }});
      }});
      if (!items.length) {{
        items.push({{ id: 'ap_demo_1', kind: 'ap', name: 'Planned AP-1', x: 240, y: 220, angle: 0 }});
      }}
      designState.items = items;
      designState.selectedId = items[0] ? items[0].id : null;
      renderDesignCenter();
    }}

    function addFloorplanItem(kind) {{
      const id = `${{kind}}_${{Date.now()}}`;
      const count = designState.items.filter(i => i.kind === kind).length + 1;
      designState.items.push({{
        id,
        kind,
        name: kind === 'ap' ? `AP-${{count}}` : `Camera-${{count}}`,
        x: 180 + (count * 40) % 400,
        y: 200 + (count * 30) % 200,
        angle: 0,
      }});
      designState.selectedId = id;
      renderDesignCenter();
    }}

    function updateDesignItemAngle(angle) {{
      const it = designState.items.find(i => i.id === designState.selectedId);
      if (!it) return;
      it.angle = parseInt(angle, 10) || 0;
      renderDesignCenter();
    }}

    function removeFloorplanItem(id) {{
      designState.items = designState.items.filter(i => i.id !== id);
      if (designState.selectedId === id) designState.selectedId = null;
      renderDesignCenter();
    }}

    function startFloorplanDrag(evt, id) {{
      evt.stopPropagation();
      designState.selectedId = id;
      const stage = document.getElementById('fp-stage');
      if (!stage) return;
      const rect = stage.getBoundingClientRect();
      const it = designState.items.find(i => i.id === id);
      if (!it) return;
      const startX = evt.clientX;
      const startY = evt.clientY;
      const origX = it.x;
      const origY = it.y;

      function onMove(ev) {{
        it.x = Math.max(20, Math.min(rect.width - 20, origX + (ev.clientX - startX)));
        it.y = Math.max(20, Math.min(rect.height - 20, origY + (ev.clientY - startY)));
        renderDesignCenter();
      }}
      function onUp() {{
        window.removeEventListener('mousemove', onMove);
        window.removeEventListener('mouseup', onUp);
      }}
      window.addEventListener('mousemove', onMove);
      window.addEventListener('mouseup', onUp);
    }}

    function addRackUnit(name, model, role, u) {{
      const list = ensureRackItems();
      list.push({{ id: `rack_${{Date.now()}}`, name, model, role, u }});
      renderDesignCenter();
    }}

    function moveRackUnit(idx, dir) {{
      const list = ensureRackItems();
      const target = idx + dir;
      if (target < 0 || target >= list.length) return;
      const tmp = list[idx];
      list[idx] = list[target];
      list[target] = tmp;
      renderDesignCenter();
    }}

    function removeRackUnit(idx) {{
      const list = ensureRackItems();
      list.splice(idx, 1);
      renderDesignCenter();
    }}

    function renderDesignCenter() {{
      const container = document.getElementById('design-container');
      if (!container) return;

      const subTabsHtml = `
        <div class="export-toolbar">
          <div>
            <h2 style="font-size:16px; color:var(--text-primary); margin-bottom:4px;">&#x1F3A8; UniFi Design Center Studio</h2>
            <div style="font-size:12px; color:var(--text-secondary);">
              Floorplan WiFi &amp; Camera coverage planner, 19&quot; Rack Elevation estimator, and Bill of Materials (BOM).
            </div>
          </div>
          <div class="export-actions">
            <button class="btn-auth ${{designState.subTab === 'floorplan' ? 'btn-login' : ''}}" onclick="switchDesignSubTab('floorplan')">&#x1F5FA; Floorplan &amp; Coverage</button>
            <button class="btn-auth ${{designState.subTab === 'rack' ? 'btn-login' : ''}}" onclick="switchDesignSubTab('rack')">&#x1F5C4; Rack Elevation</button>
            <button class="btn-auth ${{designState.subTab === 'bom' ? 'btn-login' : ''}}" onclick="switchDesignSubTab('bom')">&#x1F9FE; Bill of Materials (BOM)</button>
          </div>
        </div>
      `;

      if (designState.subTab === 'floorplan') {{
        const pxPerFt = 100 / Math.max(5, designState.scaleFtPer100Px);
        const bandRadiusFt = designState.band === '2.4G' ? 55 : (designState.band === '6G' ? 28 : 40);
        const rStrong = Math.round(bandRadiusFt * 0.45 * pxPerFt);
        const rMed = Math.round(bandRadiusFt * 0.75 * pxPerFt);
        const rEdge = Math.round(bandRadiusFt * pxPerFt);
        const selItem = designState.items.find(i => i.id === designState.selectedId);

        const svgItems = designState.items.map(it => {{
          const isSel = it.id === designState.selectedId;
          if (it.kind === 'ap') {{
            return `
              <g transform="translate(${{it.x}}, ${{it.y}})" style="cursor:move;" onmousedown="startFloorplanDrag(event, '${{escapeHtml(it.id)}}')">
                <circle r="${{rEdge}}" fill="rgba(59,130,246,0.08)" stroke="rgba(59,130,246,0.35)" stroke-dasharray="4,4" />
                <circle r="${{rMed}}" fill="rgba(16,185,129,0.12)" stroke="rgba(16,185,129,0.45)" />
                <circle r="${{rStrong}}" fill="rgba(16,185,129,0.22)" />
                <circle r="14" fill="#1e293b" stroke="${{isSel ? '#ffffff' : '#3b82f6'}}" stroke-width="${{isSel ? 2.5 : 1.5}}" />
                <text y="4" text-anchor="middle" fill="#fff" font-size="9" font-weight="700">AP</text>
                <text y="26" text-anchor="middle" fill="#e2e8f0" font-size="10.5" font-weight="600">${{escapeHtml(it.name)}}</text>
              </g>
            `;
          }}
          const fovLen = Math.round(35 * pxPerFt);
          const rad1 = (it.angle - 35) * Math.PI / 180;
          const rad2 = (it.angle + 35) * Math.PI / 180;
          const x1 = Math.round(Math.cos(rad1) * fovLen);
          const y1 = Math.round(Math.sin(rad1) * fovLen);
          const x2 = Math.round(Math.cos(rad2) * fovLen);
          const y2 = Math.round(Math.sin(rad2) * fovLen);
          return `
            <g transform="translate(${{it.x}}, ${{it.y}})" style="cursor:move;" onmousedown="startFloorplanDrag(event, '${{escapeHtml(it.id)}}')">
              <path d="M 0 0 L ${{x1}} ${{y1}} A ${{fovLen}} ${{fovLen}} 0 0 1 ${{x2}} ${{y2}} Z" fill="rgba(239,68,68,0.18)" stroke="rgba(239,68,68,0.5)" />
              <circle r="12" fill="#1e293b" stroke="${{isSel ? '#ffffff' : '#ef4444'}}" stroke-width="${{isSel ? 2.5 : 1.5}}" />
              <text y="3.5" text-anchor="middle" fill="#fff" font-size="8" font-weight="700">CAM</text>
              <text y="24" text-anchor="middle" fill="#fca5a5" font-size="10" font-weight="600">${{escapeHtml(it.name)}}</text>
            </g>
          `;
        }}).join('');

        container.innerHTML = subTabsHtml + `
          <div class="cap-card" style="margin-bottom:14px;">
            <div style="display:flex; gap:10px; flex-wrap:wrap; align-items:center; margin-bottom:10px;">
              <label class="btn-mini" style="cursor:pointer;">
                &#x1F5BC; Upload Floorplan Image
                <input type="file" accept="image/*" style="display:none;" onchange="uploadFloorplanBg(event)" />
              </label>
              <button class="btn-mini" onclick="loadFloorplanFromTopology()">&#x1F4E5; Load APs &amp; Cams from Map</button>
              <button class="btn-mini" onclick="addFloorplanItem('ap')">+ Add AP</button>
              <button class="btn-mini" onclick="addFloorplanItem('cam')">+ Add Camera</button>
              <span style="font-size:12px; color:var(--text-secondary); margin-left:6px;">Band:
                <select onchange="designState.band=this.value; renderDesignCenter();" style="background:var(--bg-primary); color:var(--text-primary); border:1px solid var(--border); border-radius:4px; padding:3px 6px;">
                  <option value="2.4G" ${{designState.band === '2.4G' ? 'selected' : ''}}>2.4 GHz (Long Range)</option>
                  <option value="5G" ${{designState.band === '5G' ? 'selected' : ''}}>5 GHz (Balanced)</option>
                  <option value="6G" ${{designState.band === '6G' ? 'selected' : ''}}>6 GHz (High Density)</option>
                </select>
              </span>
              <span style="font-size:12px; color:var(--text-secondary);">Scale (ft/100px):
                <input type="number" min="5" max="100" value="${{designState.scaleFtPer100Px}}" onchange="designState.scaleFtPer100Px=parseInt(this.value,10)||20; renderDesignCenter();" style="width:58px; background:var(--bg-primary); color:var(--text-primary); border:1px solid var(--border); border-radius:4px; padding:3px 6px;" />
              </span>
              ${{selItem && selItem.kind === 'cam' ? `
                <span style="font-size:12px; color:#fca5a5;">Cam Angle:
                  <input type="range" min="0" max="359" value="${{selItem.angle}}" oninput="updateDesignItemAngle(this.value)" />
                </span>
              ` : ''}}
              ${{selItem ? `<button class="btn-mini" style="color:#fca5a5;" onclick="removeFloorplanItem('${{escapeHtml(selItem.id)}}')">Remove Selected</button>` : ''}}
            </div>
            <div class="floorplan-stage" id="fp-stage">
              ${{designState.bgDataUrl ? `<img src="${{designState.bgDataUrl}}" style="position:absolute; inset:0; width:100%; height:100%; object-fit:contain; opacity:0.65; pointer-events:none;" />` : ''}}
              <svg width="100%" height="100%" style="position:relative; z-index:2;">
                ${{svgItems}}
              </svg>
            </div>
          </div>
        `;
      }} else if (designState.subTab === 'rack') {{
        const list = ensureRackItems();
        const totalU = list.reduce((acc, r) => acc + (r.u || 1), 0);
        const recRack = totalU <= 6 ? '6U Wall-Mount' : (totalU <= 12 ? '12U Cabinet' : (totalU <= 18 ? '18U Rack' : (totalU <= 24 ? '24U Rack' : '42U Full Rack')));
        let currentU = 1;
        const rowsHtml = list.map((r, idx) => {{
          const uRange = r.u > 1 ? `${{currentU}}U-${{currentU + r.u - 1}}U` : `${{currentU}}U`;
          currentU += r.u;
          return `
            <div class="rack-unit" style="min-height:${{r.u * 36}}px;">
              <div>
                <span style="color:#60a5fa; font-weight:800; margin-right:8px;">${{uRange}}</span>
                <strong>${{escapeHtml(r.name)}}</strong>
                <span style="color:var(--text-secondary); margin-left:6px;">(${{escapeHtml(r.model)}})</span>
              </div>
              <div style="display:flex; gap:4px;">
                <button class="btn-mini" onclick="moveRackUnit(${{idx}}, -1)">&uarr;</button>
                <button class="btn-mini" onclick="moveRackUnit(${{idx}}, 1)">&darr;</button>
                <button class="btn-mini" onclick="removeRackUnit(${{idx}})">&times;</button>
              </div>
            </div>
          `;
        }}).join('');

        container.innerHTML = subTabsHtml + `
          <div class="cap-grid">
            <div class="cap-card">
              <h3>19&quot; Rack Elevation (${{totalU}}U Used &mdash; Recommended: ${{recRack}})</h3>
              <div style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:12px;">
                <button class="btn-mini" onclick="addRackUnit('24-Port Patch Panel', 'PATCH24', 'accessory', 1)">+ 1U Patch Panel</button>
                <button class="btn-mini" onclick="addRackUnit('UniFi NVR (UNVR)', 'UNVR', 'nvr', 1)">+ 1U UNVR</button>
                <button class="btn-mini" onclick="addRackUnit('SmartPower UPS 2U', 'UPS2U', 'power', 2)">+ 2U UPS</button>
              </div>
              <div class="rack-frame">
                ${{rowsHtml || '<div style="color:var(--text-muted); padding:16px; text-align:center;">No rack-mounted devices yet. Add items above or connect a controller.</div>'}}
              </div>
            </div>
          </div>
        `;
      }} else {{
        const bom = computeBomSummary();
        const rowsHtml = bom.items.map(b => `
          <tr>
            <td><strong>${{escapeHtml(b.model)}}</strong></td>
            <td>${{escapeHtml(b.role.toUpperCase())}}</td>
            <td>${{b.qty}}</td>
            <td>${{b.portsTotal}}</td>
            <td>${{b.poeBudgetW}} W</td>
            <td>$${{b.unitPrice}}</td>
            <td><strong>$${{b.qty * b.unitPrice}}</strong></td>
          </tr>
        `).join('');

        container.innerHTML = subTabsHtml + `
          <div class="cap-grid">
            <div class="cap-card">
              <h3>Port &amp; PoE Power Summary</h3>
              <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:10px; font-size:12px;">
                <div style="background:var(--bg-primary); padding:10px; border-radius:8px; border:1px solid var(--border);">
                  <div style="color:var(--text-secondary);">Switch / GW Ports</div>
                  <div style="font-size:16px; font-weight:700; margin-top:2px;">${{bom.totalPortsUsed}} / ${{bom.totalPortsAvailable}} Used</div>
                </div>
                <div style="background:var(--bg-primary); padding:10px; border-radius:8px; border:1px solid var(--border);">
                  <div style="color:var(--text-secondary);">PoE Draw vs. Budget</div>
                  <div style="font-size:16px; font-weight:700; margin-top:2px; color:${{bom.totalPoeDrawW > bom.totalPoeBudgetW ? '#fca5a5' : '#10b981'}};">${{bom.totalPoeDrawW}} W / ${{bom.totalPoeBudgetW}} W</div>
                </div>
                <div style="background:var(--bg-primary); padding:10px; border-radius:8px; border:1px solid var(--border);">
                  <div style="color:var(--text-secondary);">Estimated Hardware Total</div>
                  <div style="font-size:16px; font-weight:700; margin-top:2px; color:#60a5fa;">$${{bom.totalCost.toLocaleString()}}</div>
                </div>
              </div>
            </div>
          </div>
          <div class="sheet-card">
            <div class="sheet-card-header">
              <h3>Bill of Materials (BOM)</h3>
              <button class="btn-mini" onclick="downloadSectionCsv('BOM_Budget')">&#x2B07; Export BOM CSV</button>
            </div>
            <div class="sheet-table-wrap">
              <table class="sheet-table">
                <thead><tr><th>Model</th><th>Role</th><th>Qty</th><th>Ports</th><th>PoE Budget</th><th>Est. Unit</th><th>Subtotal</th></tr></thead>
                <tbody>${{rowsHtml || '<tr><td colspan="7" style="text-align:center; color:var(--text-muted);">No devices in topology</td></tr>'}}</tbody>
              </table>
            </div>
          </div>
        `;
      }}
    }}

    function toggleRightInspector(forceShow) {{
      const sidebar = document.getElementById('sidebar-right');
      const tab = document.getElementById('inspector-restore-tab');
      if (!sidebar || !tab) return;
      const shouldCollapse = forceShow === true ? false : !sidebar.classList.contains('collapsed');
      sidebar.classList.toggle('collapsed', shouldCollapse);
      tab.classList.toggle('visible', shouldCollapse);
      try {{
        localStorage.setItem('unifi_inspector_collapsed', shouldCollapse ? '1' : '0');
      }} catch (e) {{}}
    }}

    function toggleLeftVlanPanel(forceShow) {{
      const sidebar = document.getElementById('sidebar-left');
      const tab = document.getElementById('vlan-restore-tab');
      if (!sidebar || !tab) return;
      const shouldCollapse = forceShow === true ? false : !sidebar.classList.contains('collapsed');
      sidebar.classList.toggle('collapsed', shouldCollapse);
      tab.classList.toggle('visible', shouldCollapse);
      try {{
        localStorage.setItem('unifi_vlan_panel_collapsed', shouldCollapse ? '1' : '0');
      }} catch (e) {{}}
    }}

    (function restoreInspectorState() {{
      try {{
        if (localStorage.getItem('unifi_inspector_collapsed') === '1') {{
          const sidebar = document.getElementById('sidebar-right');
          const tab = document.getElementById('inspector-restore-tab');
          if (sidebar && tab) {{
            sidebar.classList.add('collapsed');
            tab.classList.add('visible');
          }}
        }}
        if (localStorage.getItem('unifi_vlan_panel_collapsed') === '1') {{
          const lSidebar = document.getElementById('sidebar-left');
          const lTab = document.getElementById('vlan-restore-tab');
          if (lSidebar && lTab) {{
            lSidebar.classList.add('collapsed');
            lTab.classList.add('visible');
          }}
        }}
      }} catch (e) {{}}
    }})();

    window.addEventListener('DOMContentLoaded', init);
  </script>
</body>
</html>
"""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)
