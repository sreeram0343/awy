"use client";

import React, { useState } from "react";
import { CheckIcon, TasksIcon } from "./AwyIcons";

interface TaskItem {
  id: string;
  title: string;
  category: "College Project" | "Daily Tasks" | "Dev Work";
  dueDate: string;
  completed: boolean;
  priority: "High" | "Medium" | "Low";
}

interface TasksViewProps {
  language: "en" | "ml";
  onTriggerVoiceQuery?: (query: string) => void;
}

export const TasksView: React.FC<TasksViewProps> = ({ language, onTriggerVoiceQuery }) => {
  const [filter, setFilter] = useState<string>("All");
  const [tasks, setTasks] = useState<TaskItem[]>([
    {
      id: "t1",
      title: "AI Project Standup at 10:00 AM with Guide",
      category: "Daily Tasks",
      dueDate: "Today, 10:00 AM",
      completed: true,
      priority: "High",
    },
    {
      id: "t2",
      title: "Email research synthesis summary to Dr. Menon",
      category: "Daily Tasks",
      dueDate: "Today, 11:30 AM",
      completed: true,
      priority: "Medium",
    },
    {
      id: "t3",
      title: "Complete literature review on multimodal reasoning models",
      category: "College Project",
      dueDate: "Today, 2:30 PM",
      completed: true,
      priority: "High",
    },
    {
      id: "t4",
      title: "Benchmark dense visual token encoders against baseline",
      category: "College Project",
      dueDate: "Tomorrow, 6:00 PM",
      completed: false,
      priority: "High",
    },
    {
      id: "t5",
      title: "Implement streaming barge-in tests in sreeram0343/Evo-Adapt repo",
      category: "Dev Work",
      dueDate: "Friday",
      completed: false,
      priority: "Medium",
    },
    {
      id: "t6",
      title: "Prepare slide deck for final year presentation defense",
      category: "College Project",
      dueDate: "Next Monday",
      completed: false,
      priority: "High",
    },
  ]);

  const [newTaskTitle, setNewTaskTitle] = useState("");
  const [newTaskCategory, setNewTaskCategory] = useState<TaskItem["category"]>("College Project");

  const toggleTask = (id: string) => {
    setTasks(
      tasks.map((t) => (t.id === id ? { ...t, completed: !t.completed } : t))
    );
  };

  const handleAddTask = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTaskTitle.trim()) return;
    const newTask: TaskItem = {
      id: `t-${Date.now()}`,
      title: newTaskTitle.trim(),
      category: newTaskCategory,
      dueDate: "Upcoming",
      completed: false,
      priority: "Medium",
    };
    setTasks([newTask, ...tasks]);
    setNewTaskTitle("");
  };

  const filtered = tasks.filter((t) => {
    if (filter === "All") return true;
    if (filter === "Completed") return t.completed;
    if (filter === "Active") return !t.completed;
    return t.category === filter;
  });

  const completedCount = tasks.filter((t) => t.completed).length;

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between border-b border-slate-200/80 pb-5 gap-4">
        <div>
          <div className="flex items-center space-x-2">
            <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
              Tasks & Milestone Execution
            </h1>
            <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700">
              {completedCount}/{tasks.length} Completed
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Autonomous multi-agent planning and progress tracking integrated with your workspace.
          </p>
        </div>

        {/* AI Decompose Button */}
        {onTriggerVoiceQuery && (
          <button
            onClick={() => onTriggerVoiceQuery("Plan my college project")}
            className="flex items-center space-x-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:from-blue-700 hover:to-indigo-700 transition"
          >
            <TasksIcon className="h-4 w-4" />
            <span>AI Auto-Plan Project</span>
          </button>
        )}
      </div>

      {/* Filter Tabs */}
      <div className="mt-6 flex flex-wrap items-center gap-2">
        {["All", "Active", "Completed", "College Project", "Daily Tasks", "Dev Work"].map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`rounded-xl px-3.5 py-1.5 text-xs font-medium transition ${
              filter === f
                ? "bg-slate-900 text-white font-semibold shadow-2xs"
                : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"
            }`}
          >
            {f}
          </button>
        ))}
      </div>

      {/* Add New Task Form */}
      <form onSubmit={handleAddTask} className="mt-4 flex gap-2">
        <input
          type="text"
          value={newTaskTitle}
          onChange={(e) => setNewTaskTitle(e.target.value)}
          placeholder="Add a new milestone or action item..."
          className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-900 placeholder-slate-400 focus:border-blue-500 focus:outline-hidden shadow-2xs"
        />
        <select
          value={newTaskCategory}
          onChange={(e) => setNewTaskCategory(e.target.value as TaskItem["category"])}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700 focus:border-blue-500 shadow-2xs"
        >
          <option value="College Project">College Project</option>
          <option value="Daily Tasks">Daily Tasks</option>
          <option value="Dev Work">Dev Work</option>
        </select>
        <button
          type="submit"
          className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-2xs hover:bg-blue-700 transition"
        >
          Add Task
        </button>
      </form>

      {/* Tasks List */}
      <div className="mt-5 space-y-2.5">
        {filtered.map((task) => (
          <div
            key={task.id}
            onClick={() => toggleTask(task.id)}
            className={`flex items-center justify-between rounded-2xl border p-4 cursor-pointer transition select-none ${
              task.completed
                ? "border-slate-200/60 bg-slate-50/50 opacity-75"
                : "border-slate-200 bg-white shadow-2xs hover:border-blue-300"
            }`}
          >
            <div className="flex items-center space-x-3.5">
              {/* Checkbox */}
              <div
                className={`flex h-5 w-5 items-center justify-center rounded-lg border transition ${
                  task.completed
                    ? "border-blue-600 bg-blue-600 text-white"
                    : "border-slate-300 bg-white hover:border-blue-500"
                }`}
              >
                {task.completed && <CheckIcon className="h-3.5 w-3.5" />}
              </div>

              <div>
                <p
                  className={`text-xs font-semibold ${
                    task.completed ? "text-slate-400 line-through" : "text-slate-800"
                  }`}
                >
                  {task.title}
                </p>
                <div className="mt-1 flex items-center space-x-2 text-[11px] text-slate-400">
                  <span className="font-medium text-slate-500">{task.category}</span>
                  <span>•</span>
                  <span>{task.dueDate}</span>
                </div>
              </div>
            </div>

            {/* Priority Badge */}
            <span
              className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${
                task.priority === "High"
                  ? "bg-red-50 text-red-700 border border-red-200/60"
                  : task.priority === "Medium"
                  ? "bg-amber-50 text-amber-700 border border-amber-200/60"
                  : "bg-slate-100 text-slate-600"
              }`}
            >
              {task.priority}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};
