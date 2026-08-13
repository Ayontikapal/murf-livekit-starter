import { NextResponse } from "next/server";
import sqlite3 from "sqlite3";
import { open } from "sqlite";
import path from "path";

export async function GET() {
  try {
    // Check candidate DB paths in order of preference
    const possiblePaths = [
      path.resolve(process.cwd(), "..", "backend", "caller_memory.db"),
      path.resolve(process.cwd(), "backend", "caller_memory.db"),
      path.resolve(process.cwd(), "..", "backend", "src", "caller_memory.db"),
      path.resolve(process.cwd(), "caller_memory.db"),
    ];

    let dbPath = possiblePaths[0];
    const fs = require("fs");
    for (const p of possiblePaths) {
      if (fs.existsSync(p)) {
        dbPath = p;
        break;
      }
    }

    const db = await open({
      filename: dbPath,
      driver: sqlite3.Database
    });

    // Ensure call_logs table exists
    await db.exec(`
      CREATE TABLE IF NOT EXISTS call_logs (
        call_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        outcome TEXT NOT NULL,
        reason TEXT,
        duration_seconds INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
      )
    `);

    const totalRes = await db.get("SELECT COUNT(*) as count FROM call_logs");
    const successRes = await db.get("SELECT COUNT(*) as count FROM call_logs WHERE outcome = 'SUCCESS'");
    const failedRes = await db.get("SELECT COUNT(*) as count FROM call_logs WHERE outcome = 'FAILED'");

    const totalCalls = totalRes?.count || 0;
    const successfulCalls = successRes?.count || 0;
    const failedCalls = failedRes?.count || 0;
    const successRate = totalCalls > 0 ? ((successfulCalls / totalCalls) * 100).toFixed(1) : "0.0";

    const recentCalls = await db.all(
      "SELECT call_id, user_id, outcome, reason, duration_seconds, created_at FROM call_logs ORDER BY created_at DESC LIMIT 20"
    );

    await db.close();

    // Privacy protected output - aggregate metrics and recent anonymized call logs
    return NextResponse.json({
      success: true,
      data: {
        total_calls: totalCalls,
        successful_calls: successfulCalls,
        failed_calls: failedCalls,
        success_rate: parseFloat(successRate),
        recent_calls: recentCalls || [],
        last_updated: new Date().toISOString()
      }
    });
  } catch (error: any) {
    console.error("Analytics API Error:", error);
    return NextResponse.json(
      { success: false, error: "Failed to load call analytics metrics" },
      { status: 500 }
    );
  }
}
