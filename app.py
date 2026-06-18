import os
import re
from datetime import datetime, timedelta
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import gradio as gr

# Define Custom Theme & Styles
css = """
body {
    background-color: #0b0f19 !important;
    color: #f8fafc !important;
}
.gradio-container {
    max-width: 1200px !important;
    margin: 0 auto !important;
    font-family: 'Outfit', 'Inter', -apple-system, sans-serif !important;
    background: transparent !important;
}
.glass-panel {
    background: rgba(17, 24, 39, 0.65) !important;
    backdrop-filter: blur(12px) !important;
    -webkit-backdrop-filter: blur(12px) !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 16px !important;
    box-shadow: 0 10px 30px -10px rgba(0, 0, 0, 0.5) !important;
    padding: 24px;
    margin-bottom: 20px;
}
.gradient-text {
    background: linear-gradient(135deg, #6366f1 0%, #a855f7 50%, #ec4899 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-weight: 800;
}
.theme-button {
    background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%) !important;
    border: none !important;
    color: white !important;
    border-radius: 8px !important;
    box-shadow: 0 4px 14px 0 rgba(99, 102, 241, 0.4) !important;
    transition: all 0.3s ease !important;
    font-weight: 600 !important;
}
.theme-button:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 6px 20px 0 rgba(99, 102, 241, 0.6) !important;
}
.clear-button {
    background: rgba(30, 41, 59, 0.5) !important;
    border: 1px solid rgba(255, 255, 255, 0.1) !important;
    color: #cbd5e1 !important;
    transition: all 0.3s ease !important;
}
.clear-button:hover {
    background: rgba(239, 68, 68, 0.2) !important;
    border-color: rgba(239, 68, 68, 0.4) !important;
    color: #ef4444 !important;
}
.sample-button {
    background: rgba(99, 102, 241, 0.15) !important;
    border: 1px solid rgba(99, 102, 241, 0.3) !important;
    color: #c7d2fe !important;
    transition: all 0.3s ease !important;
}
.sample-button:hover {
    background: rgba(99, 102, 241, 0.25) !important;
}
.accent-card {
    background: linear-gradient(135deg, rgba(99, 102, 241, 0.1) 0%, rgba(124, 58, 237, 0.05) 100%) !important;
    border: 1px solid rgba(99, 102, 241, 0.15) !important;
}
"""

# Helper: Default Exam Date (14 days from today)
def get_default_exam_date():
    return (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")

# Core Scheduler Algorithm
def generate_study_plan(subjects_data, daily_max_hours=8):
    today = datetime.now().date()
    subjects = []
    
    for s in subjects_data:
        try:
            ex_date = datetime.strptime(s["exam_date"], "%Y-%m-%d").date()
        except Exception:
            continue
            
        days_left = (ex_date - today).days
        if days_left <= 0:
            continue
            
        syllabus_raw = s.get("syllabus", "")
        if not syllabus_raw.strip():
            units = ["Unit 1", "Unit 2", "Unit 3", "Unit 4", "Unit 5"]
        else:
            units = [u.strip() for u in syllabus_raw.split(",") if u.strip()]
            if not units:
                units = ["Unit 1", "Unit 2", "Unit 3", "Unit 4", "Unit 5"]
                
        subjects.append({
            "name": s["name"],
            "exam_date": ex_date,
            "days_left": days_left,
            "priority": s["priority"],
            "units": units,
            "study_hours": s["study_hours"],
        })
        
    if not subjects:
        return None
        
    max_days = max(s["days_left"] for s in subjects)
    plan = []
    
    prio_weights = {"High": 1.6, "Medium": 1.0, "Low": 0.6}
    
    for day_idx in range(max_days + 1):
        current_date = today + timedelta(days=day_idx)
        current_date_str = current_date.strftime("%Y-%m-%d")
        
        # Check active subjects for this day (exam is in the future)
        active_subjects = []
        exam_subjects_today = []
        
        for s in subjects:
            days_to_exam = (s["exam_date"] - current_date).days
            if days_to_exam > 0:
                active_subjects.append((s, days_to_exam))
            elif days_to_exam == 0:
                exam_subjects_today.append(s)
                
        # Register exams first
        for s in exam_subjects_today:
            plan.append({
                "Date": current_date_str,
                "Subject": s["name"],
                "Task": "🎓 EXAM DAY! (Final showdown)",
                "Study Time": "0 Hours",
                "Status": "Pending"
            })
            
        if not active_subjects:
            continue
            
        # Calculate urgencies
        subject_urgencies = []
        for s, days_to_exam in active_subjects:
            p_weight = prio_weights.get(s["priority"], 1.0)
            urgency = p_weight * (30.0 / (days_to_exam + 1))
            subject_urgencies.append((s, urgency, days_to_exam))
            
        # Sort by urgency
        subject_urgencies.sort(key=lambda x: x[1], reverse=True)
        
        # Select at most 2 subjects to study per day
        subjects_to_study = subject_urgencies[:2]
        allocated_hours_today = 0
        
        for s, urgency, days_to_exam in subjects_to_study:
            if allocated_hours_today >= daily_max_hours:
                break
                
            pref_hours = s["study_hours"]
            hours_allowed = min(pref_hours, daily_max_hours - allocated_hours_today)
            if hours_allowed <= 0:
                continue
                
            allocated_hours_today += hours_allowed
            
            # Map timeline to task types:
            total_days_limit = s["days_left"]
            current_day_relative = total_days_limit - days_to_exam
            
            units = s["units"]
            if current_day_relative < total_days_limit * 0.60:
                # Study units sequentially
                unit_idx = current_day_relative % len(units)
                task = f"Study {units[unit_idx]} (Core Concepts)"
            elif current_day_relative < total_days_limit * 0.85:
                # Active revision
                unit_idx = current_day_relative % len(units)
                task = f"Active Revision: Recall {units[unit_idx]}"
            else:
                # Mock Exams & Practice
                task = "Practice mock exams & review past papers"
                
            plan.append({
                "Date": current_date_str,
                "Subject": s["name"],
                "Task": task,
                "Study Time": f"{hours_allowed} Hours",
                "Status": "Pending"
            })
            
    df = pd.DataFrame(plan)
    if df.empty:
        return None
        
    df["Date_dt"] = pd.to_datetime(df["Date"])
    df = df.sort_values(by=["Date_dt", "Subject"]).reset_index(drop=True)
    df = df.drop(columns=["Date_dt"])
    return df

# UI Renderers
def render_dashboard_html(df):
    if df is None or df.empty:
        return "<div class='glass-panel' style='padding: 20px; text-align: center; color: #94a3b8;'>No active study schedule. Add subjects and generate a plan!</div>"
        
    total_days = df["Date"].nunique()
    df_study = df[df["Study Time"] != "0 Hours"].copy()
    
    if not df_study.empty:
        df_study["Hours"] = df_study["Study Time"].str.replace(" Hours", "").astype(float)
        total_hours = int(df_study["Hours"].sum())
    else:
        total_hours = 0
        
    num_subjects = df["Subject"].nunique()
    
    completed = len(df[df.get("Status", "Pending") == "Completed"])
    total_tasks = len(df)
    progress_pct = int((completed / total_tasks) * 100) if total_tasks > 0 else 0
    
    # Today's tasks
    today_str = datetime.now().strftime("%Y-%m-%d")
    todays_tasks = df[df["Date"] == today_str]
    
    todays_tasks_html = ""
    if todays_tasks.empty:
        todays_tasks_html = "<p style='color: #a855f7; font-weight: 500; text-align: center; margin: 20px 0;'>🎉 No study scheduled for today! Rest or work ahead.</p>"
    else:
        for idx, row in todays_tasks.iterrows():
            status_color = "#10b981" if row.get("Status", "Pending") == "Completed" else "#f59e0b"
            status_text = "● Completed" if row.get("Status", "Pending") == "Completed" else "○ Pending"
            is_exam = "EXAM" in str(row["Task"])
            card_border = "#ef4444" if is_exam else "#6366f1"
            card_bg = "rgba(239, 68, 68, 0.1)" if is_exam else "rgba(99, 102, 241, 0.1)"
            
            todays_tasks_html += f"""
            <div style="background: {card_bg}; border-left: 4px solid {card_border}; padding: 14px; margin-bottom: 12px; border-radius: 0 8px 8px 0;">
                <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                    <div style="font-weight: bold; color: #f8fafc; font-size: 1.1em;">{row['Subject']}</div>
                    <span style="color: {status_color}; font-size: 0.85em; font-weight: 600;">{status_text}</span>
                </div>
                <div style="color: #94a3b8; font-size: 0.95em; margin: 6px 0 10px 0;">{row['Task']}</div>
                <div style="display: flex; align-items: center; gap: 8px;">
                    <span style="background: rgba(255, 255, 255, 0.08); color: #cbd5e1; padding: 2px 8px; border-radius: 4px; font-size: 0.8em; border: 1px solid rgba(255, 255, 255, 0.05);">⏱️ {row['Study Time']}</span>
                </div>
            </div>
            """
            
    html = f"""
    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 24px;">
        <div style="padding: 16px; text-align: center; border-radius: 12px; background: rgba(30, 41, 59, 0.3); border: 1px solid rgba(255, 255, 255, 0.06);">
            <div style="font-size: 2.2em; font-weight: 800; color: #6366f1;">{num_subjects}</div>
            <div style="font-size: 0.8em; color: #94a3b8; margin-top: 4px; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600;">Subjects</div>
        </div>
        <div style="padding: 16px; text-align: center; border-radius: 12px; background: rgba(30, 41, 59, 0.3); border: 1px solid rgba(255, 255, 255, 0.06);">
            <div style="font-size: 2.2em; font-weight: 800; color: #a855f7;">{total_days}</div>
            <div style="font-size: 0.8em; color: #94a3b8; margin-top: 4px; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600;">Total Days</div>
        </div>
        <div style="padding: 16px; text-align: center; border-radius: 12px; background: rgba(30, 41, 59, 0.3); border: 1px solid rgba(255, 255, 255, 0.06);">
            <div style="font-size: 2.2em; font-weight: 800; color: #10b981;">{total_hours}h</div>
            <div style="font-size: 0.8em; color: #94a3b8; margin-top: 4px; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600;">Study Hours</div>
        </div>
        <div style="padding: 16px; text-align: center; border-radius: 12px; background: rgba(30, 41, 59, 0.3); border: 1px solid rgba(255, 255, 255, 0.06);">
            <div style="font-size: 2.2em; font-weight: 800; color: #f59e0b;">{progress_pct}%</div>
            <div style="font-size: 0.8em; color: #94a3b8; margin-top: 4px; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600;">Progress</div>
            <div style="width: 80%; background: #1e293b; height: 6px; border-radius: 3px; margin: 8px auto 0; overflow: hidden; border: 1px solid rgba(255, 255, 255, 0.05);">
                <div style="width: {progress_pct}%; background: linear-gradient(90deg, #f59e0b, #e11d48); height: 100%; border-radius: 3px;"></div>
            </div>
        </div>
    </div>
    
    <div style="padding: 20px; border-radius: 12px; background: rgba(30, 41, 59, 0.2); border: 1px solid rgba(255, 255, 255, 0.06); margin-bottom: 20px;">
        <h3 style="margin-top: 0; margin-bottom: 16px; font-size: 1.2em; color: #f8fafc; border-bottom: 1px solid rgba(255, 255, 255, 0.08); padding-bottom: 8px; display: flex; justify-content: space-between; align-items: center;">
            <span>📅 Today's Study Agenda</span>
            <span style="font-size: 0.75em; font-weight: normal; background: #1e293b; padding: 2px 10px; border-radius: 12px; color: #94a3b8; border: 1px solid rgba(255, 255, 255, 0.05);">{today_str}</span>
        </h3>
        {todays_tasks_html}
    </div>
    """
    return html

def generate_analytics_chart(df):
    if df is None or df.empty:
        return None
        
    df_study = df[df["Study Time"] != "0 Hours"].copy()
    if df_study.empty:
        return None
        
    df_study["Hours"] = df_study["Study Time"].str.replace(" Hours", "").astype(float)
    summary = df_study.groupby("Subject")["Hours"].sum().reset_index()
    
    plt.style.use('dark_background')
    fig, ax = plt.subplots(figsize=(6, 4.2), facecolor='none')
    ax.set_facecolor('none')
    
    colors = ['#6366f1', '#a855f7', '#ec4899', '#3b82f6', '#10b981', '#f59e0b']
    
    wedges, texts, autotexts = ax.pie(
        summary["Hours"],
        labels=summary["Subject"],
        autopct='%1.1f%%',
        startangle=140,
        colors=colors[:len(summary)],
        textprops=dict(color="#cbd5e1", fontsize=10),
        wedgeprops=dict(width=0.4, edgecolor='#1e293b', linewidth=2) # Donut chart style
    )
    
    for autotext in autotexts:
        autotext.set_color('#ffffff')
        autotext.set_weight('bold')
        autotext.set_fontsize(9)
        
    plt.title("Study Hour Distribution", color="#f8fafc", fontsize=12, pad=10, weight='bold')
    plt.tight_layout()
    
    filepath = "study_distribution.png"
    plt.savefig(filepath, dpi=300, transparent=True)
    plt.close()
    return filepath

# Export Functions
def export_printable_html(df):
    if df is None or df.empty:
        return None
        
    html_content = """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Smart Study Plan</title>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            color: #1e293b;
            margin: 40px;
            background: #f8fafc;
        }
        .header {
            text-align: center;
            margin-bottom: 40px;
            border-bottom: 2px solid #6366f1;
            padding-bottom: 20px;
        }
        .header h1 {
            color: #4f46e5;
            margin: 0;
            font-size: 2.3em;
        }
        .header p {
            color: #64748b;
            margin-top: 8px;
            font-size: 1.1em;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            background: white;
            box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);
            border-radius: 10px;
            overflow: hidden;
            margin-bottom: 30px;
        }
        th, td {
            padding: 14px 20px;
            text-align: left;
        }
        th {
            background: #4f46e5;
            color: white;
            font-weight: 600;
            text-transform: uppercase;
            font-size: 0.85em;
            letter-spacing: 0.05em;
        }
        tr {
            border-bottom: 1px solid #e2e8f0;
        }
        tr:last-child {
            border-bottom: none;
        }
        tr:nth-child(even) {
            background: #f8fafc;
        }
        .badge {
            display: inline-block;
            padding: 4px 10px;
            border-radius: 9999px;
            font-size: 0.8em;
            font-weight: 600;
        }
        .badge-study {
            background: #e0e7ff;
            color: #3730a3;
        }
        .badge-revision {
            background: #fef3c7;
            color: #92400e;
        }
        .badge-exam {
            background: #fee2e2;
            color: #991b1b;
        }
        .footer {
            text-align: center;
            font-size: 0.9em;
            color: #94a3b8;
            margin-top: 50px;
            border-top: 1px solid #e2e8f0;
            padding-top: 20px;
        }
        @media print {
            body {
                margin: 20px;
                background: white;
            }
            table {
                box-shadow: none;
            }
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>📚 My Smart Study Schedule</h1>
        <p>Personalized learning map generated on {date_generated}</p>
    </div>
    <table>
        <thead>
            <tr>
                <th>Date</th>
                <th>Subject</th>
                <th>Task / Daily Agenda</th>
                <th>Study Time</th>
            </tr>
        </thead>
        <tbody>"""
        
    for idx, row in df.iterrows():
        task_str = str(row["Task"])
        if "Study" in task_str:
            badge_class = "badge-study"
        elif "Revision" in task_str or "Recall" in task_str:
            badge_class = "badge-revision"
        elif "EXAM" in task_str:
            badge_class = "badge-exam"
        else:
            badge_class = "badge-study"
            
        html_content += f"""
            <tr>
                <td><strong>{row['Date']}</strong></td>
                <td>{row['Subject']}</td>
                <td><span class="badge {badge_class}">{task_str}</span></td>
                <td>{row['Study Time']}</td>
            </tr>"""
            
    html_content += """
        </tbody>
    </table>
    <div class="footer">
        <p>Keep pushing! Consistency is the path to mastery. Generated by Smart Study Planner.</p>
    </div>
</body>
</html>"""

    html_content = html_content.format(date_generated=datetime.now().strftime("%Y-%m-%d %H:%M"))
    filepath = "study_plan.html"
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html_content)
    return filepath

def export_excel(df):
    if df is None or df.empty:
        return None
    filepath = "study_plan.xlsx"
    df.to_excel(filepath, index=False)
    return filepath

# Gradio Setup Functions
def load_sample_subjects():
    today = datetime.now()
    sample_data = [
        {
            "name": "Algorithms & Data Structures",
            "exam_date": (today + timedelta(days=8)).strftime("%Y-%m-%d"),
            "priority": "High",
            "study_hours": 3,
            "syllabus": "Graph Algorithms, Dynamic Programming, Trees, Sorting, Recursion"
        },
        {
            "name": "Database Systems",
            "exam_date": (today + timedelta(days=12)).strftime("%Y-%m-%d"),
            "priority": "Medium",
            "study_hours": 2,
            "syllabus": "Normalization, SQL Joins, Indexing, Transaction ACIDs"
        },
        {
            "name": "Computer Networks",
            "exam_date": (today + timedelta(days=5)).strftime("%Y-%m-%d"),
            "priority": "High",
            "study_hours": 2,
            "syllabus": "OSI Layers, TCP Handshake, IP Routing, DNS Lookup"
        }
    ]
    df = pd.DataFrame(sample_data)
    return sample_data, df, ""

def clear_subjects():
    return [], pd.DataFrame(columns=["name", "exam_date", "priority", "study_hours", "syllabus"]), ""

def add_subject(name, exam_date, study_hours, priority, syllabus, current_list):
    if not name.strip():
        return current_list, pd.DataFrame(current_list) if current_list else pd.DataFrame(columns=["name", "exam_date", "priority", "study_hours", "syllabus"]), "❌ Subject name cannot be empty."
        
    try:
        ex_date = datetime.strptime(exam_date, "%Y-%m-%d").date()
        if ex_date <= datetime.now().date():
            return current_list, pd.DataFrame(current_list) if current_list else pd.DataFrame(columns=["name", "exam_date", "priority", "study_hours", "syllabus"]), "❌ Exam date must be a future date."
    except ValueError:
        return current_list, pd.DataFrame(current_list) if current_list else pd.DataFrame(columns=["name", "exam_date", "priority", "study_hours", "syllabus"]), "❌ Invalid date format. Please use YYYY-MM-DD."
        
    new_sub = {
        "name": name.strip(),
        "exam_date": exam_date,
        "study_hours": int(study_hours),
        "priority": priority,
        "syllabus": syllabus.strip()
    }
    
    # Check if subject name already exists to avoid duplicates
    updated_list = [s for s in current_list if s["name"].lower() != name.strip().lower()]
    updated_list.append(new_sub)
    
    df = pd.DataFrame(updated_list)
    return updated_list, df, f"✅ Added/Updated subject '{name}' successfully!"

# Plan Generation Bridge
def on_generate_plan(subjects_list, daily_max):
    if not subjects_list:
        return (
            None, 
            "<div class='glass-panel' style='padding: 20px; text-align: center; color: #ef4444;'>❌ Please add at least one subject before generating a study plan.</div>",
            None,
            gr.update(visible=False),
            gr.update(choices=[]),
            gr.update(choices=[], value=[])
        )
        
    df = generate_study_plan(subjects_list, daily_max)
    if df is None or df.empty:
        return (
            None,
            "<div class='glass-panel' style='padding: 20px; text-align: center; color: #ef4444;'>❌ Failed to generate plan. Ensure all exam dates are in the future.</div>",
            None,
            gr.update(visible=False),
            gr.update(choices=[]),
            gr.update(choices=[], value=[])
        )
        
    dash_html = render_dashboard_html(df)
    chart_path = generate_analytics_chart(df)
    
    # Export initial files
    export_printable_html(df)
    export_excel(df)
    
    # Get unique dates for progress selector
    unique_dates = sorted(df["Date"].unique().tolist())
    
    return (
        df,
        dash_html,
        chart_path,
        gr.update(visible=True), # Make outputs block visible
        gr.update(choices=unique_dates, value=unique_dates[0] if unique_dates else None),
        get_tasks_for_date(unique_dates[0] if unique_dates else None, df)
    )

# Progress Tracking Updates
def get_tasks_for_date(date_val, df):
    if df is None or df.empty or not date_val:
        return gr.update(choices=[], value=[])
        
    day_tasks = df[df["Date"] == date_val]
    choices = []
    values = []
    
    for idx, row in day_tasks.iterrows():
        choice_str = f"{row['Subject']} | {row['Task']} ({row['Study Time']})"
        choices.append(choice_str)
        if row.get("Status", "Pending") == "Completed":
            values.append(choice_str)
            
    return gr.update(choices=choices, value=values)

def update_task_status(selected_choices, date_val, df):
    if df is None or df.empty or not date_val:
        return df, "", None, None, None
        
    # Mark all tasks for this date as Pending first
    df.loc[df["Date"] == date_val, "Status"] = "Pending"
    
    for choice in selected_choices:
        parts = choice.split(" | ")
        if len(parts) == 2:
            sub = parts[0].strip()
            task_time = parts[1]
            task_end_idx = task_time.rfind(" (")
            if task_end_idx != -1:
                task = task_time[:task_end_idx].strip()
                df.loc[(df["Date"] == date_val) & (df["Subject"] == sub) & (df["Task"] == task), "Status"] = "Completed"
                
    dash_html = render_dashboard_html(df)
    chart_path = generate_analytics_chart(df)
    
    # Re-export files to update data downloads
    html_path = export_printable_html(df)
    excel_path = export_excel(df)
    
    return df, dash_html, chart_path, html_path, excel_path

# Pomodoro HTML & JS Components (Separated to satisfy Gradio 6 security warnings)
pomodoro_html_widget = """
<div id="pomodoro-card" class="timer-card" style="margin: 0 auto; max-width: 340px; background: rgba(30, 41, 59, 0.4); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 16px; padding: 24px; text-align: center; box-shadow: 0 10px 25px rgba(0,0,0,0.4);">
    <h3 style="margin-top:0; color: #f8fafc; font-size: 1.3em;">⏱️ Study Focus Timer</h3>
    
    <div class="modes" style="display:flex; justify-content: space-around; margin-bottom: 20px; background: rgba(15, 23, 42, 0.6); padding: 4px; border-radius: 8px;">
        <button class="mode-btn active" style="background: #6366f1; border:none; color:white; padding: 6px 12px; font-size:0.85em; cursor:pointer; border-radius:6px; transition: 0.2s;">Study (25m)</button>
        <button class="mode-btn" style="background: transparent; border:none; color:#94a3b8; padding: 6px 12px; font-size:0.85em; cursor:pointer; border-radius:6px; transition: 0.2s;">Break (5m)</button>
        <button class="mode-btn" style="background: transparent; border:none; color:#94a3b8; padding: 6px 12px; font-size:0.85em; cursor:pointer; border-radius:6px; transition: 0.2s;">Long Break (15m)</button>
    </div>
    
    <div class="circle-container" style="position:relative; width:200px; height:200px; margin: 0 auto 16px;">
        <svg width="200" height="200" style="transform: rotate(-90deg);">
            <circle cx="100" cy="100" r="80" stroke="rgba(255,255,255,0.05)" stroke-width="6" fill="transparent"/>
            <circle class="progress-ring__circle" cx="100" cy="100" r="80" stroke="#6366f1" stroke-width="6" fill="transparent" style="transition: stroke-dashoffset 0.35s; transform-origin: 50% 50%;"/>
        </svg>
        <div id="time-display" style="position:absolute; top:50%; left:50%; transform: translate(-50%, -50%); font-size: 2.3em; font-weight: bold; color: #f8fafc; font-family: monospace;">25:00</div>
    </div>
    
    <div style="display:flex; justify-content:center; gap:12px; margin-bottom: 20px;">
        <button id="start-btn" style="background:#10b981; border:none; color:white; padding: 8px 20px; font-weight:bold; cursor:pointer; border-radius:6px; width:90px; transition:0.2s;">Start</button>
        <button id="reset-btn" style="background:#475569; border:none; color:white; padding: 8px 20px; font-weight:bold; cursor:pointer; border-radius:6px; width:90px; transition:0.2s;">Reset</button>
    </div>
    
    <div style="display:flex; justify-content:space-between; font-size:0.8em; color:#94a3b8; border-top:1px solid rgba(255,255,255,0.08); padding-top:12px;">
        <label>Study: <input type="number" id="study-time" value="25" min="1" max="90" style="width:40px; background:rgba(15,23,42,0.6); border:1px solid rgba(255,255,255,0.1); color:white; text-align:center; border-radius:4px;"></label>
        <label>Break: <input type="number" id="break-time" value="5" min="1" max="30" style="width:40px; background:rgba(15,23,42,0.6); border:1px solid rgba(255,255,255,0.1); color:white; text-align:center; border-radius:4px;"></label>
    </div>
</div>
"""

pomodoro_js_widget = """
<script>
(function() {
    function initPomodoro() {
        var card = document.getElementById('pomodoro-card');
        if (!card || card.dataset.initialized) return;
        card.dataset.initialized = 'true';
        
        var circle = card.querySelector('.progress-ring__circle');
        var timeDisplay = card.querySelector('#time-display');
        var startBtn = card.querySelector('#start-btn');
        var resetBtn = card.querySelector('#reset-btn');
        var studyInput = card.querySelector('#study-time');
        var breakInput = card.querySelector('#break-time');
        var modeBtns = card.querySelectorAll('.mode-btn');
        
        var timerId = null;
        var isRunning = false;
        var currentMode = 'study';
        var timeLeft = 25 * 60;
        var totalDuration = 25 * 60;
        
        var radius = circle.r.baseVal.value;
        var circumference = radius * 2 * Math.PI;
        circle.style.strokeDasharray = `${circumference} ${circumference}`;
        
        function setProgress(percent) {
            const offset = circumference - (percent / 100) * circumference;
            circle.style.strokeDashoffset = offset;
        }
        
        function updateDisplay() {
            const minutes = Math.floor(timeLeft / 60);
            const seconds = timeLeft % 60;
            timeDisplay.textContent = `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
            const percent = (timeLeft / totalDuration) * 100;
            setProgress(percent);
        }
        
        function playBeep() {
            try {
                let ctx = new (window.AudioContext || window.webkitAudioContext)();
                let osc = ctx.createOscillator();
                let gain = ctx.createGain();
                osc.connect(gain);
                gain.connect(ctx.destination);
                osc.type = "sine";
                osc.frequency.value = 880; 
                gain.gain.setValueAtTime(0.5, ctx.currentTime);
                gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.8);
                osc.start();
                osc.stop(ctx.currentTime + 0.8);
            } catch(e) {}
        }
        
        function toggleTimer() {
            if (isRunning) {
                clearInterval(timerId);
                isRunning = false;
                startBtn.textContent = 'Start';
                startBtn.style.background = '#10b981';
            } else {
                isRunning = true;
                startBtn.textContent = 'Pause';
                startBtn.style.background = '#e11d48';
                timerId = setInterval(function() {
                    if (timeLeft > 0) {
                        timeLeft--;
                        updateDisplay();
                    } else {
                        clearInterval(timerId);
                        isRunning = false;
                        startBtn.textContent = 'Start';
                        startBtn.style.background = '#10b981';
                        playBeep();
                        alert(currentMode === 'study' ? '🎯 Study session completed! Take a break.' : '☕ Break completed! Time to focus.');
                        resetTimer();
                    }
                }, 1000);
            }
        }
        
        function resetTimer() {
            clearInterval(timerId);
            isRunning = false;
            startBtn.textContent = 'Start';
            startBtn.style.background = '#10b981';
            
            const studyVal = parseInt(studyInput.value) || 25;
            const breakVal = parseInt(breakInput.value) || 5;
            
            if (currentMode === 'study') {
                timeLeft = studyVal * 60;
                circle.style.stroke = "#6366f1";
            } else if (currentMode === 'short') {
                timeLeft = breakVal * 60;
                circle.style.stroke = "#10b981";
            } else {
                timeLeft = 15 * 60;
                circle.style.stroke = "#a855f7";
            }
            totalDuration = timeLeft;
            updateDisplay();
        }
        
        startBtn.addEventListener('click', toggleTimer);
        resetBtn.addEventListener('click', resetTimer);
        studyInput.addEventListener('change', resetTimer);
        breakInput.addEventListener('change', resetTimer);
        
        modeBtns.forEach((btn, index) => {
            btn.addEventListener('click', function() {
                modeBtns.forEach(b => {
                    b.classList.remove('active');
                    b.style.background = 'transparent';
                    b.style.color = '#94a3b8';
                });
                btn.classList.add('active');
                btn.style.background = index === 0 ? '#6366f1' : (index === 1 ? '#10b981' : '#a855f7');
                btn.style.color = 'white';
                
                if (index === 0) currentMode = 'study';
                else if (index === 1) currentMode = 'short';
                else currentMode = 'long';
                resetTimer();
            });
        });
        
        resetTimer();
    }
    
    // Check and set up
    setInterval(initPomodoro, 500);
})();
</script>
"""

# Build Gradio UI
with gr.Blocks(title="Smart Study Planner") as demo:
    # State Stores
    subjects_state = gr.State([])
    df_state = gr.State(None)
    
    # Title Banner
    gr.HTML(
        """
        <div style="text-align: center; margin: 30px 0 20px 0;">
            <h1 style="margin: 0; font-size: 2.8em;" class="gradient-text">📚 SMART STUDY PLANNER</h1>
            <p style="color: #94a3b8; font-size: 1.1em; margin-top: 8px; font-weight: 500;">
                No APIs required. Design your custom, multi-subject study schedule with dynamic progress tracking.
            </p>
        </div>
        """
    )
    
    # Tabs System
    with gr.Tabs() as tabs:
        # Tab 1: Setup
        with gr.Tab("📋 Subject Setup", id="setup_tab"):
            with gr.Row():
                # Inputs Column
                with gr.Column(scale=1):
                    gr.HTML("<h3 style='color:#e2e8f0; margin-top:0;'>➕ Add/Edit Subject</h3>")
                    
                    sub_name = gr.Textbox(
                        label="Subject Name", 
                        placeholder="e.g., Algorithms & Data Structures"
                    )
                    
                    sub_date = gr.Textbox(
                        label="Exam Date (YYYY-MM-DD)", 
                        value=get_default_exam_date(),
                        placeholder="YYYY-MM-DD"
                    )
                    
                    sub_hours = gr.Slider(
                        minimum=1, 
                        maximum=8, 
                        value=2, 
                        step=1, 
                        label="Daily Target Study Time (Hours)"
                    )
                    
                    sub_priority = gr.Radio(
                        choices=["High", "Medium", "Low"], 
                        value="Medium", 
                        label="Priority / Difficulty"
                    )
                    
                    sub_syllabus = gr.Textbox(
                        label="Syllabus Topics / Units (comma separated)", 
                        placeholder="e.g., Unit 1, Unit 2, Unit 3, Unit 4, Unit 5",
                        lines=2
                    )
                    
                    status_message = gr.Markdown("", label="Action Status")
                    
                    with gr.Row():
                        btn_add = gr.Button("Add/Update Subject", elem_classes="theme-button")
                        btn_sample = gr.Button("Load Sample Data", elem_classes="sample-button")
                        btn_clear = gr.Button("Clear All", elem_classes="clear-button")
                        
                # Active Subjects Table
                with gr.Column(scale=1):
                    gr.HTML("<h3 style='color:#e2e8f0; margin-top:0;'>📝 Configured Subjects</h3>")
                    subjects_table = gr.Dataframe(
                        headers=["name", "exam_date", "priority", "study_hours", "syllabus"],
                        datatype=["str", "str", "str", "number", "str"],
                        column_count=(5, "fixed"),
                        wrap=True,
                        interactive=False,
                        value=pd.DataFrame(columns=["name", "exam_date", "priority", "study_hours", "syllabus"])
                    )
                    
                    gr.HTML("<div style='margin-top: 20px;'></div>")
                    daily_limit = gr.Slider(
                        minimum=2, 
                        maximum=12, 
                        value=6, 
                        step=1, 
                        label="Maximum Total Daily Study Limit (All Subjects)"
                    )
                    
                    btn_generate = gr.Button("⚡ Generate AI Study Schedule", elem_classes="theme-button", size="lg")
                    
        # Tab 2: Dashboard & Reports
        with gr.Tab("📊 Dashboard & Tracker", id="dashboard_tab"):
            # Outer block to show/hide when plan is generated
            with gr.Column(visible=False) as outputs_block:
                with gr.Row():
                    # Metrics & Agenda
                    with gr.Column(scale=2):
                        dashboard_panel = gr.HTML()
                        
                        # Progress Tracker panel
                        with gr.Column(elem_classes="glass-panel accent-card"):
                            gr.HTML("<h3 style='margin-top:0; color:#e2e8f0;'>🎯 Task Progress Tracker</h3>")
                            
                            with gr.Row():
                                date_select = gr.Dropdown(label="Select Study Date", choices=[])
                                
                            task_checkboxes = gr.CheckboxGroup(
                                label="Scheduled Study Tasks (Check to mark completed)", 
                                choices=[]
                            )
                            
                            btn_update_progress = gr.Button("Update Task Status", elem_classes="theme-button")
                            
                    # Visual Analytics & Exports
                    with gr.Column(scale=1):
                        gr.HTML("<div class='glass-panel'><h3 style='margin-top:0; color:#e2e8f0;'>📈 Study Distribution</h3></div>")
                        analytics_image = gr.Image(label="Distribution Chart", interactive=False)
                        
                        gr.HTML("<div style='margin-top:15px;'></div>")
                        
                        with gr.Column(elem_classes="glass-panel"):
                            gr.HTML("<h3 style='margin-top:0; color:#e2e8f0;'>💾 Download Options</h3>")
                            html_download = gr.File(label="Printable HTML Study Guide")
                            excel_download = gr.File(label="Excel Spreadsheet")
                            
        # Tab 3: Detailed Table
        with gr.Tab("🗂️ Detailed Schedule", id="table_tab"):
            with gr.Column():
                gr.HTML("<h3 style='color:#e2e8f0; margin-top:0;'>📅 Full Schedule Details</h3>")
                detailed_table = gr.Dataframe(
                    headers=["Date", "Subject", "Task", "Study Time", "Status"],
                    datatype=["str", "str", "str", "str", "str"],
                    column_count=(5, "fixed"),
                    wrap=True,
                    interactive=False
                )
                
        # Tab 4: Pomodoro
        with gr.Tab("⏱️ Focus Timer", id="timer_tab"):
            with gr.Row():
                with gr.Column():
                    gr.HTML(pomodoro_html_widget)
                    
    # Interactivity Wire-up
    # Load sample subjects
    btn_sample.click(
        fn=load_sample_subjects,
        inputs=[],
        outputs=[subjects_state, subjects_table, status_message]
    )
    
    # Clear subjects
    btn_clear.click(
        fn=clear_subjects,
        inputs=[],
        outputs=[subjects_state, subjects_table, status_message]
    )
    
    # Add subject
    btn_add.click(
        fn=add_subject,
        inputs=[sub_name, sub_date, sub_hours, sub_priority, sub_syllabus, subjects_state],
        outputs=[subjects_state, subjects_table, status_message]
    )
    
    # Generate schedule
    btn_generate.click(
        fn=on_generate_plan,
        inputs=[subjects_state, daily_limit],
        outputs=[
            df_state, 
            dashboard_panel, 
            analytics_image, 
            outputs_block,
            date_select,
            task_checkboxes
        ]
    )
    
    # Detailed schedule display
    btn_generate.click(
        fn=lambda df: df if df is not None else pd.DataFrame(columns=["Date", "Subject", "Task", "Study Time", "Status"]),
        inputs=[df_state],
        outputs=[detailed_table]
    )
    
    # Generate files on load
    btn_generate.click(
        fn=lambda df: (export_printable_html(df), export_excel(df)),
        inputs=[df_state],
        outputs=[html_download, excel_download]
    )
    
    # Progress select date
    date_select.change(
        fn=get_tasks_for_date,
        inputs=[date_select, df_state],
        outputs=[task_checkboxes]
    )
    
    # Progress update button
    btn_update_progress.click(
        fn=update_task_status,
        inputs=[task_checkboxes, date_select, df_state],
        outputs=[
            df_state, 
            dashboard_panel, 
            analytics_image,
            html_download,
            excel_download
        ]
    )
    
    # Update detailed table on progress change
    btn_update_progress.click(
        fn=lambda df: df,
        inputs=[df_state],
        outputs=[detailed_table]
    )

if __name__ == "__main__":
    demo.launch(share=True, css=css, head=pomodoro_js_widget)
