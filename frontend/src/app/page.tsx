"use client";

import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Play, TerminalSquare, ShieldAlert, CheckCircle2, Cpu, Loader2 } from 'lucide-react';

export default function Dashboard() {
  const [goalInput, setGoalInput] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const [logs, setLogs] = useState<string[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);

  // Simulation of websocket connection
  useEffect(() => {
    // In a real app, this would be: new WebSocket('ws://localhost:8000/api/v1/ws/events')
    const simulatedLog = setInterval(() => {
      if (isProcessing && logs.length < 5) {
        setLogs(prev => [...prev, `[System] Executing step ${prev.length + 1}...`]);
      }
    }, 2000);
    return () => clearInterval(simulatedLog);
  }, [isProcessing, logs]);

  const startGoal = () => {
    if (!goalInput) return;
    setIsProcessing(true);
    setLogs([`[Initialize] Received goal: "${goalInput}"`, '[Planner] Decomposing into sub-tasks...']);
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-200 p-8 font-sans selection:bg-indigo-500/30">
      <div className="max-w-6xl mx-auto space-y-8">
        
        {/* Header */}
        <header className="flex items-center justify-between border-b border-slate-800 pb-6">
          <div className="flex items-center space-x-3">
            <div className="p-2 bg-indigo-500/10 rounded-lg border border-indigo-500/20">
              <Cpu className="w-6 h-6 text-indigo-400" />
            </div>
            <div>
              <h1 className="text-2xl font-semibold bg-gradient-to-r from-white to-slate-400 bg-clip-text text-transparent">Jarvis OS</h1>
              <p className="text-sm text-slate-500">Autonomous Agent Platform</p>
            </div>
          </div>
          <div className="flex items-center space-x-2 text-sm px-3 py-1.5 bg-emerald-500/10 border border-emerald-500/20 rounded-full text-emerald-400">
            <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            <span>System Online</span>
          </div>
        </header>

        {/* Main Input Area */}
        <motion.div 
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="relative group"
        >
          <div className="absolute inset-0 bg-gradient-to-r from-indigo-500 to-purple-500 rounded-2xl blur opacity-20 group-hover:opacity-30 transition duration-500" />
          <div className="relative bg-slate-900 border border-slate-800 p-2 rounded-2xl flex items-center shadow-2xl">
            <input 
              type="text" 
              value={goalInput}
              onChange={(e) => setGoalInput(e.target.value)}
              placeholder="Enter a high-level goal (e.g., 'Find backend internships and apply to 5 of them')"
              className="w-full bg-transparent border-none outline-none text-lg px-4 py-3 placeholder:text-slate-600 text-slate-100"
              onKeyDown={(e) => e.key === 'Enter' && startGoal()}
            />
            <button 
              onClick={startGoal}
              className="ml-2 bg-indigo-600 hover:bg-indigo-500 text-white px-6 py-3 rounded-xl font-medium flex items-center space-x-2 transition-colors"
            >
              <span>Execute</span>
              <Play className="w-4 h-4 fill-current" />
            </button>
          </div>
        </motion.div>

        {/* Dashboard Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          
          {/* Agent Terminal */}
          <motion.div 
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            className="lg:col-span-2 bg-[#0c0c0e] border border-slate-800 rounded-2xl overflow-hidden shadow-xl"
          >
            <div className="bg-slate-900/50 border-b border-slate-800 px-4 py-3 flex items-center space-x-2">
              <TerminalSquare className="w-4 h-4 text-slate-400" />
              <span className="text-sm font-medium text-slate-300">Live Agent Execution Stream</span>
            </div>
            <div className="p-4 font-mono text-sm space-y-2 h-[400px] overflow-y-auto">
              {!isProcessing && logs.length === 0 && (
                <div className="text-slate-600 italic h-full flex items-center justify-center">Awaiting goal input...</div>
              )}
              <AnimatePresence>
                {logs.map((log, i) => (
                  <motion.div 
                    key={i} 
                    initial={{ opacity: 0, x: -10 }}
                    animate={{ opacity: 1, x: 0 }}
                    className="text-emerald-400"
                  >
                    <span className="text-slate-500 select-none mr-3">{new Date().toISOString().split('T')[1].split('.')[0]}</span>
                    {log}
                  </motion.div>
                ))}
                {isProcessing && (
                  <motion.div 
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    className="text-slate-500 flex items-center space-x-2 mt-4"
                  >
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Agent is thinking...</span>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </motion.div>

          {/* Side Panel: Approvals & World State */}
          <div className="space-y-6">
            
            {/* Pending Approvals */}
            <motion.div 
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              className="bg-slate-900 border border-amber-500/20 rounded-2xl overflow-hidden shadow-xl"
            >
              <div className="bg-amber-500/10 border-b border-amber-500/20 px-4 py-3 flex items-center space-x-2">
                <ShieldAlert className="w-4 h-4 text-amber-500" />
                <span className="text-sm font-medium text-amber-500">Pending Approvals</span>
              </div>
              <div className="p-4">
                {approvals.length === 0 ? (
                  <div className="text-slate-500 text-sm text-center py-6">No pending actions require your approval.</div>
                ) : (
                  <div className="space-y-3">
                    {approvals.map((app, i) => (
                      <div key={i} className="bg-slate-950 border border-slate-800 p-3 rounded-lg text-sm">
                        <p className="font-medium text-slate-200">{app.action_name}</p>
                        <div className="flex space-x-2 mt-3">
                          <button className="flex-1 bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-400 py-1.5 rounded-md transition-colors">Approve</button>
                          <button className="flex-1 bg-red-500/20 hover:bg-red-500/30 text-red-400 py-1.5 rounded-md transition-colors">Reject</button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </motion.div>

            {/* World State Summary */}
            <motion.div 
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.1 }}
              className="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden shadow-xl"
            >
              <div className="border-b border-slate-800 px-4 py-3 flex items-center space-x-2">
                <CheckCircle2 className="w-4 h-4 text-slate-400" />
                <span className="text-sm font-medium text-slate-300">World State Progress</span>
              </div>
              <div className="p-6 text-center">
                <div className="text-4xl font-bold text-indigo-400 mb-2">0%</div>
                <div className="w-full bg-slate-950 h-2 rounded-full overflow-hidden">
                  <div className="bg-indigo-500 w-0 h-full transition-all duration-1000" />
                </div>
              </div>
            </motion.div>

          </div>
        </div>
      </div>
    </div>
  );
}
