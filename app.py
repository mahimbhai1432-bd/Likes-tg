# ============================================
# FF LIKES TELEGRAM BOT - ULTIMATE VERSION 7.2
# ============================================
# Developed by: @mahim_offcial_143
# Version: 7.2 (With Admin Password)
# ============================================

import os
import json
import time
import random
import hashlib
import logging
import asyncio
import aiohttp
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)
from telegram.constants import ParseMode
import pytz

# ============================================
# CONFIGURATION
# ============================================
TOKEN = "7774401429:AAHXO2j6aBKA195NyvlBIt9jSeKVYFyRyC0"  # Replace with your bot token

# 🔐 ADMIN CREDENTIALS
ADMIN_USERNAME = "mahim_offcial_143"
ADMIN_PASSWORD = "mahim143"  # 👈 এটা আপনার অ্যাডমিন পাসওয়ার্ড
ADMIN_ID = 6443270744  # Replace with your Telegram ID

API_URL = "https://ff.api.emonaxc.com/like?key=L1L8XP&uid={uid}"
TIMEZONE = pytz.timezone('Asia/Dhaka')

# Database setup
DB_NAME = "ff_likes_bot.db"

# ============================================
# DATABASE CLASS
# ============================================
class Database:
    def __init__(self):
        self.conn = sqlite3.connect(DB_NAME, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.create_tables()
        self.create_admin_user()
    
    def create_tables(self):
        # Users table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT,
                telegram_id TEXT,
                device_id TEXT,
                is_banned INTEGER DEFAULT 0,
                is_admin INTEGER DEFAULT 0,
                created_at TEXT,
                expires_at TEXT,
                last_like_time TEXT,
                last_like_uid TEXT,
                uid_history TEXT DEFAULT '{}',
                total_likes_given INTEGER DEFAULT 0,
                cooldown_until TEXT
            )
        ''')
        
        # Admin settings
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS admin_settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        
        # Auto-like schedule
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS auto_schedule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uid TEXT,
                is_active INTEGER DEFAULT 1,
                created_by TEXT
            )
        ''')
        
        # Ban list
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS ban_list (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                reason TEXT,
                banned_by TEXT,
                banned_at TEXT
            )
        ''')
        
        # Login logs
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS login_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                telegram_id TEXT,
                device_id TEXT,
                login_time TEXT
            )
        ''')
        
        # Like history
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS like_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                uid TEXT,
                likes_given INTEGER,
                timestamp TEXT
            )
        ''')
        
        self.conn.commit()
    
    def create_admin_user(self):
        """এডমিন ইউজার তৈরি করুন যদি না থাকে"""
        admin = self.get_user(ADMIN_USERNAME)
        if not admin:
            device_id = hashlib.sha256(f"{ADMIN_USERNAME}{time.time()}".encode()).hexdigest()[:32]
            expires_at = (datetime.now() + timedelta(days=3650)).isoformat()  # 10 years
            self.cursor.execute('''
                INSERT INTO users 
                (username, password, telegram_id, device_id, is_admin, created_at, expires_at, 
                 last_like_time, last_like_uid, uid_history, total_likes_given, cooldown_until)
                VALUES (?, ?, ?, ?, 1, ?, ?, NULL, NULL, '{}', 0, NULL)
            ''', (ADMIN_USERNAME, ADMIN_PASSWORD, str(ADMIN_ID), device_id, 
                  datetime.now().isoformat(), expires_at))
            self.conn.commit()
            print(f"✅ Admin user created: {ADMIN_USERNAME}")
    
    def add_user(self, username, password, telegram_id, device_id, is_admin=0):
        try:
            expires_at = (datetime.now() + timedelta(days=30)).isoformat()
            self.cursor.execute('''
                INSERT INTO users 
                (username, password, telegram_id, device_id, is_admin, created_at, expires_at, 
                 last_like_time, last_like_uid, uid_history, total_likes_given, cooldown_until)
                VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL, '{}', 0, NULL)
            ''', (username, password, telegram_id, device_id, is_admin, 
                  datetime.now().isoformat(), expires_at))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
    
    def get_user(self, username):
        self.cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        return self.cursor.fetchone()
    
    def get_user_by_telegram(self, telegram_id):
        self.cursor.execute('SELECT * FROM users WHERE telegram_id = ?', (telegram_id,))
        return self.cursor.fetchone()
    
    def verify_user(self, username, password):
        user = self.get_user(username)
        if user and user[2] == password and user[5] == 0:
            if datetime.now().isoformat() > user[8]:
                return None
            return user
        return None
    
    def update_device_id(self, username, device_id):
        self.cursor.execute('UPDATE users SET device_id = ? WHERE username = ?', (device_id, username))
        self.conn.commit()
    
    def update_like_time(self, username, uid, likes=100):
        user = self.get_user(username)
        if user:
            now = datetime.now()
            cooldown_until = (now + timedelta(hours=24)).isoformat()
            
            uid_history = json.loads(user[11] or '{}')
            today = now.date().isoformat()
            if today not in uid_history:
                uid_history[today] = []
            uid_history[today].append(uid)
            
            total_likes = user[12] + likes
            
            self.cursor.execute('''
                UPDATE users 
                SET last_like_time = ?, 
                    last_like_uid = ?,
                    uid_history = ?,
                    total_likes_given = ?,
                    cooldown_until = ?
                WHERE username = ?
            ''', (now.isoformat(), uid, json.dumps(uid_history), total_likes, cooldown_until, username))
            self.conn.commit()
            
            # লাইক হিস্টরিতে সংরক্ষণ
            self.cursor.execute('''
                INSERT INTO like_history (username, uid, likes_given, timestamp)
                VALUES (?, ?, ?, ?)
            ''', (username, uid, likes, now.isoformat()))
            self.conn.commit()
            
            return True
        return False
    
    def can_user_like(self, username):
        user = self.get_user(username)
        if not user:
            return False, "User not found"
        
        # ✅ শুধুমাত্র অ্যাডমিন আনলিমিটেড
        if user[6] == 1:  # is_admin
            return True, "Admin - Unlimited"
        
        # ❌ সকল ইউজারের জন্য ২৪ ঘন্টা কুলডাউন
        cooldown_until = user[13]
        if cooldown_until:
            cooldown_time = datetime.fromisoformat(cooldown_until)
            if datetime.now() < cooldown_time:
                remaining = cooldown_time - datetime.now()
                hours = remaining.seconds // 3600
                minutes = (remaining.seconds % 3600) // 60
                return False, f"⏳ {hours} ঘন্টা {minutes} মিনিট বাকি আছে"
        
        return True, "Ready"
    
    def get_user_last_uid(self, username):
        user = self.get_user(username)
        if user:
            return user[10]
        return None
    
    def ban_user(self, username, reason, banned_by):
        self.cursor.execute('UPDATE users SET is_banned = 1 WHERE username = ?', (username,))
        self.cursor.execute('''
            INSERT INTO ban_list (username, reason, banned_by, banned_at)
            VALUES (?, ?, ?, ?)
        ''', (username, reason, banned_by, datetime.now().isoformat()))
        self.conn.commit()
    
    def unban_user(self, username):
        self.cursor.execute('UPDATE users SET is_banned = 0 WHERE username = ?', (username,))
        self.conn.commit()
    
    def extend_user(self, username, days):
        user = self.get_user(username)
        if user:
            new_expiry = datetime.fromisoformat(user[8]) + timedelta(days=days)
            self.cursor.execute('UPDATE users SET expires_at = ? WHERE username = ?', 
                              (new_expiry.isoformat(), username))
            self.conn.commit()
            return True
        return False
    
    def get_all_users(self):
        self.cursor.execute('''
            SELECT username, is_banned, is_admin, expires_at, total_likes_given, last_like_time, last_like_uid 
            FROM users
        ''')
        return self.cursor.fetchall()
    
    def add_auto_uid(self, uid, created_by):
        try:
            self.cursor.execute('INSERT INTO auto_schedule (uid, created_by) VALUES (?, ?)', (uid, created_by))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
    
    def remove_auto_uid(self, uid):
        self.cursor.execute('DELETE FROM auto_schedule WHERE uid = ?', (uid,))
        self.conn.commit()
    
    def get_auto_uids(self):
        self.cursor.execute('SELECT uid FROM auto_schedule WHERE is_active = 1')
        return [row[0] for row in self.cursor.fetchall()]
    
    def get_ban_list(self):
        self.cursor.execute('SELECT username, reason, banned_by, banned_at FROM ban_list ORDER BY banned_at DESC')
        return self.cursor.fetchall()
    
    def get_stats(self):
        total = self.cursor.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        banned = self.cursor.execute('SELECT COUNT(*) FROM users WHERE is_banned = 1').fetchone()[0]
        admin = self.cursor.execute('SELECT COUNT(*) FROM users WHERE is_admin = 1').fetchone()[0]
        active = total - banned
        return total, active, banned, admin
    
    def log_login(self, username, telegram_id, device_id):
        self.cursor.execute('''
            INSERT INTO login_logs (username, telegram_id, device_id, login_time)
            VALUES (?, ?, ?, ?)
        ''', (username, telegram_id, device_id, datetime.now().isoformat()))
        self.conn.commit()
    
    def get_user_like_history(self, username, limit=10):
        self.cursor.execute('''
            SELECT uid, likes_given, timestamp FROM like_history 
            WHERE username = ? 
            ORDER BY timestamp DESC 
            LIMIT ?
        ''', (username, limit))
        return self.cursor.fetchall()
    
    def reset_cooldown(self, username):
        self.cursor.execute('''
            UPDATE users 
            SET cooldown_until = NULL, last_like_time = NULL 
            WHERE username = ?
        ''', (username,))
        self.conn.commit()

# ============================================
# RULES & WELCOME MESSAGES
# ============================================
WELCOME_MESSAGE_USER = """
🎉 *স্বাগতম!* 🎉

🔥 *FF LIKES PREMIUM BOT* 🔥

আপনি সফলভাবে লগইন করেছেন!

━━━━━━━━━━━━━━━━━━━━━
📋 *আপনার তথ্য:*
• ইউজারনেম: `{username}`
• স্ট্যাটাস: ✅ ইউজার
• মেয়াদ: {days_left} দিন বাকি
• ডিভাইস: 🔒 লক করা হয়েছে
━━━━━━━━━━━━━━━━━━━━━

⚡ *লাইক নেওয়ার নিয়ম:*
━━━━━━━━━━━━━━━━━━━━━
✅ **২৪ ঘন্টা পর পর ১০০ লাইক**
❌ **শুধুমাত্র একটি UID** - ২৪ ঘন্টায় একটি UID
❌ **একই UID তে বারবার লাইক নেওয়া যাবে না**
✅ **অ্যাডমিন:** ♾️ আনলিমিটেড (কোনো নিয়ম নেই)

━━━━━━━━━━━━━━━━━━━━━
📌 *নিয়মাবলী:*
━━━━━━━━━━━━━━━━━━━━━

1️⃣ *একাউন্ট ব্যবহার:*
• শুধুমাত্র আপনার দেওয়া ইউজারনেম ও পাসওয়ার্ড ব্যবহার করবেন
• অন্যের সাথে পাসওয়ার্ড শেয়ার করা সম্পূর্ণ নিষিদ্ধ
• একটি ডিভাইস থেকে শুধুমাত্র একটি অ্যাকাউন্ট চালু থাকবে

2️⃣ *লাইক নেওয়ার নিয়ম:*
• ✅ **সব ইউজার:** ২৪ ঘন্টা পর পর ১০০ লাইক
• ❌ **সব ইউজার:** শুধুমাত্র একটি UID (২৪ ঘন্টায়)
• ✅ **অ্যাডমিন:** ♾️ আনলিমিটেড, যেকোনো UID
• একই UID তে বারবার লাইক নেওয়া যাবে না

3️⃣ *ডিভাইস নিয়ম:*
• প্রথম লগইনে আপনার ডিভাইসটি পার্মানেন্ট লক হয়ে যাবে
• অন্য ডিভাইস থেকে লগইন করার চেষ্টা করলে একাউন্ট ব্যান হবে

4️⃣ *নিষিদ্ধ কাজ:*
• ❌ পাসওয়ার্ড শেয়ার করা
• ❌ একাধিক ডিভাইস ব্যবহার করা
• ❌ স্প্যাম বা এ্যাবিউজ করা
• ❌ বটকে হ্যাক করার চেষ্টা

5️⃣ *ব্যান নিয়ম:*
• নিয়ম ভঙ্গ করলে সাথে সাথে পার্মানেন্ট ব্যান
• ব্যান হওয়ার পর কোনো ভাবেই আনব্যান হবে না

6️⃣ *সাপোর্ট:*
• অ্যাডমিন: @{admin_username}
• সাপোর্ট সময়: ২৪/৭

━━━━━━━━━━━━━━━━━━━━━
💡 *দ্রুত কমান্ড:*
/like <UID> - লাইক নিন (২৪ ঘন্টা পর পর)
/status - স্ট্যাটাস দেখুন
/help - সাহায্য
/logout - লগআউট
━━━━━━━━━━━━━━━━━━━━━

🔐 *আপনার একাউন্ট সম্পূর্ণ সুরক্ষিত!*
শুভকামনা! 🎯
"""

WELCOME_MESSAGE_ADMIN = """
👑 *স্বাগতম! অ্যাডমিন!* 👑

🔥 *FF LIKES PREMIUM BOT - অ্যাডমিন প্যানেল* 🔥

আপনি সফলভাবে অ্যাডমিন হিসেবে লগইন করেছেন!

━━━━━━━━━━━━━━━━━━━━━
📋 *আপনার তথ্য:*
• ইউজারনেম: `{username}`
• স্ট্যাটাস: 👑 অ্যাডমিন
• অ্যাক্সেস: ♾️ আনলিমিটেড
━━━━━━━━━━━━━━━━━━━━━

⚡ *অ্যাডমিন ফিচারসমূহ:*
✅ **♾️ আনলিমিটেড লাইক** - কোনো কুলডাউন নেই
✅ **যেকোনো UID** - কোনো লিমিট নেই
✅ **ইউজার ম্যানেজমেন্ট** - তৈরি/ডিলিট/ব্যান
✅ **অটো-লাইক সিস্টেম** - ম্যানেজ করুন
✅ **সব স্ট্যাটিস্টিক্স** - দেখুন
✅ **কুলডাউন রিসেট** - যেকোনো সময়

━━━━━━━━━━━━━━━━━━━━━
📌 *অ্যাডমিন কমান্ড:*
/panel - অ্যাডমিন প্যানেল
/adduser - নতুন ইউজার তৈরি
/viewusers - সব ইউজার দেখুন
/banuser - ইউজার ব্যান করুন
/unbanuser - ইউজার আনব্যান করুন
/extend - ইউজার এক্সটেন্ড করুন
/addauto - অটো-লাইক ইউআইডি যোগ করুন
/removeauto - অটো-লাইক ইউআইডি রিমুভ করুন
/resetcooldown - কুলডাউন রিসেট করুন
━━━━━━━━━━━━━━━━━━━━━

🔐 *আপনার অ্যাডমিন অ্যাক্সেস সম্পূর্ণ সুরক্ষিত!*
"""

# ============================================
# BOT MAIN CLASS
# ============================================
class FFLikesBot:
    def __init__(self, token):
        self.token = token
        self.db = Database()
        self.app = None
        self.is_running = False
        self.auto_task = None
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        welcome_text = f"""
🔥 *FF LIKES PREMIUM BOT* 🔥

স্বাগতম! সবচেয়ে সুরক্ষিত Free Fire লাইক বটে!

👑 *অ্যাডমিন:* @{ADMIN_USERNAME}

━━━━━━━━━━━━━━━━━━━━━
📌 *সবাই জানুন:*
━━━━━━━━━━━━━━━━━━━━━
✅ **২৪ ঘন্টা পর পর ১০০ লাইক**
❌ **শুধুমাত্র একটি UID** (২৪ ঘন্টায়)
👑 **অ্যাডমিন:** ♾️ আনলিমিটেড

━━━━━━━━━━━━━━━━━━━━━
📌 *কমান্ডসমূহ:*
/start - এই বার্তা দেখুন
/login - আপনার একাউন্টে লগইন করুন
/help - সাহায্য ও নিয়মাবলী
/status - আপনার স্ট্যাটাস দেখুন

🔒 *সিকিউরিটি ফিচার:*
• ডিভাইস আইডি লক
• ২৪ ঘন্টা কুলডাউন
• এক UID প্রতি ২৪ ঘন্টা
• ব্যান সিস্টেম

🚀 *শুরু করতে:* /login
        """
        await update.message.reply_text(welcome_text, parse_mode=ParseMode.MARKDOWN)
    
    async def help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        help_text = f"""
📖 *FF LIKES PREMIUM BOT - সম্পূর্ণ নিয়মাবলী*

━━━━━━━━━━━━━━━━━━━━━
🔑 *লগইন সিস্টেম:*
━━━━━━━━━━━━━━━━━━━━━
• /login ব্যবহার করে লগইন করুন
• আপনার ইউজারনেম ও পাসওয়ার্ড দিন
• প্রথম লগইনে ডিভাইসটি পার্মানেন্ট লক হবে

━━━━━━━━━━━━━━━━━━━━━
⏰ *লাইক নেওয়ার নিয়ম (সব ইউজারের জন্য):*
━━━━━━━━━━━━━━━━━━━━━
✅ **২৪ ঘন্টা পর পর ১০০ লাইক**
❌ **শুধুমাত্র একটি UID** (২৪ ঘন্টায়)
❌ **একই UID তে বারবার লাইক নেওয়া যাবে না**
👑 **অ্যাডমিন:** ♾️ আনলিমিটেড (কোনো নিয়ম নেই)

━━━━━━━━━━━━━━━━━━━━━
📊 *উদাহরণ:*
━━━━━━━━━━━━━━━━━━━━━
আপনি যদি আজ সকাল ১০টায় UID `834477231` এ লাইক নেন:
• ❌ আজ আর লাইক নিতে পারবেন না
• ❌ অন্য কোনো UID তেও লাইক নিতে পারবেন না
• ✅ আগামীকাল সকাল ১০টার পর লাইক নিতে পারবেন
• ✅ নতুন UID তে লাইক নিতে পারবেন

━━━━━━━━━━━━━━━━━━━━━
👑 *অ্যাডমিনের জন্য বিশেষ সুবিধা:*
━━━━━━━━━━━━━━━━━━━━━
✅ ♾️ আনলিমিটেড লাইক
✅ যেকোনো UID তে লাইক
✅ কোনো কুলডাউন নেই
✅ কোনো UID লিমিট নেই

━━━━━━━━━━━━━━━━━━━━━
🚫 *নিয়ম ও শাস্তি:*
━━━━━━━━━━━━━━━━━━━━━
1. ❌ পাসওয়ার্ড শেয়ার = পার্মানেন্ট ব্যান
2. ❌ একাধিক ডিভাইস = পার্মানেন্ট ব্যান
3. ❌ স্প্যাম = টেম্পোরারি/সাসপেনশন
4. ❌ এ্যাবিউজ = পার্মানেন্ট ব্যান

━━━━━━━━━━━━━━━━━━━━━
📱 *যোগাযোগ:* @{ADMIN_USERNAME}

🔐 *আপনার একাউন্ট সম্পূর্ণ সুরক্ষিত!*
        """
        await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)
    
    async def login(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        
        existing = self.db.get_user_by_telegram(str(user.id))
        if existing:
            await update.message.reply_text("✅ আপনি ইতিমধ্যে লগইন করেছেন!\n/status ব্যবহার করে স্ট্যাটাস দেখুন।")
            return
        
        keyboard = [[InlineKeyboardButton("🔑 লগইন করুন", callback_data="login_start")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "🔐 *লগইন সিস্টেম*\n\n"
            "লগইন করতে নিচের বাটনে ক্লিক করুন।\n\n"
            "আপনার প্রয়োজন হবে:\n"
            "• ইউজারনেম\n"
            "• পাসওয়ার্ড\n\n"
            "⚠️ *নোট:* এই ডিভাইসটি আপনার একাউন্টের সাথে পার্মানেন্ট লক হবে!",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def handle_login_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        
        context.user_data['login_state'] = 'awaiting_username'
        
        await query.edit_message_text(
            "🔐 *আপনার ইউজারনেম দিন:*\n\n"
            "চ্যাটে আপনার ইউজারনেম টাইপ করুন।",
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        text = update.message.text.strip()
        
        # Login flow
        if context.user_data.get('login_state') == 'awaiting_username':
            context.user_data['login_username'] = text
            context.user_data['login_state'] = 'awaiting_password'
            await update.message.reply_text(
                "🔐 *আপনার পাসওয়ার্ড দিন:*\n\n"
                "চ্যাটে আপনার পাসওয়ার্ড টাইপ করুন।\n"
                "⚠️ এই মেসেজটি কোথাও সংরক্ষণ করা হবে না।",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        if context.user_data.get('login_state') == 'awaiting_password':
            username = context.user_data.get('login_username')
            password = text
            
            user_data = self.db.verify_user(username, password)
            if user_data:
                device_id = self.generate_device_id(update.effective_user)
                
                if user_data[3] and user_data[3] != device_id:
                    await update.message.reply_text(
                        "❌ *ডিভাইস লক করা আছে!*\n\n"
                        "এই একাউন্টটি ইতিমধ্যে অন্য ডিভাইস থেকে লগইন করা আছে।\n"
                        f"অ্যাডমিন: @{ADMIN_USERNAME}",
                        parse_mode=ParseMode.MARKDOWN
                    )
                    return
                
                self.db.update_device_id(username, device_id)
                self.db.cursor.execute('UPDATE users SET telegram_id = ? WHERE username = ?', 
                                     (str(user.id), username))
                self.db.conn.commit()
                self.db.log_login(username, str(user.id), device_id)
                
                context.user_data.pop('login_state', None)
                context.user_data.pop('login_username', None)
                
                await self.show_welcome(update, context, username, user_data)
            else:
                await update.message.reply_text(
                    "❌ *ভুল ইউজারনেম বা পাসওয়ার্ড!*\n\n"
                    "সঠিক তথ্য দিন।\n"
                    "পাসওয়ার্ড ভুলে গেলে অ্যাডমিনকে যোগাযোগ করুন।",
                    parse_mode=ParseMode.MARKDOWN
                )
                context.user_data.pop('login_state', None)
                context.user_data.pop('login_username', None)
            return
        
        # Logged in user
        user_data = self.db.get_user_by_telegram(str(user.id))
        if not user_data:
            await update.message.reply_text(
                "❌ *লগইন করা হয়নি!*\n\n"
                "অনুগ্রহ করে /login ব্যবহার করুন।",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        if user_data[5] == 1:
            await update.message.reply_text(
                "🚫 *আপনি ব্যান করা হয়েছে!*\n\n"
                f"অ্যাডমিন: @{ADMIN_USERNAME}",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        if datetime.now().isoformat() > user_data[8]:
            await update.message.reply_text(
                "⏰ *একাউন্ট এক্সপায়ার হয়েছে!*\n\n"
                f"রিনিউ করতে অ্যাডমিনকে যোগাযোগ করুন: @{ADMIN_USERNAME}",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        username = user_data[1]
        
        if text.startswith('/like') or text.startswith('/send'):
            await self.send_likes(update, context, username, user_data)
            return
        
        if text.startswith('/status'):
            await self.show_status(update, context, username, user_data)
            return
        
        await self.show_dashboard(update, context, username)
    
    async def show_welcome(self, update: Update, context: ContextTypes.DEFAULT_TYPE, username: str, user_data: tuple):
        expiry = datetime.fromisoformat(user_data[8])
        days_left = (expiry - datetime.now()).days
        
        is_admin = user_data[6] == 1
        
        if is_admin:
            welcome_text = WELCOME_MESSAGE_ADMIN.format(username=username)
            await update.message.reply_text(welcome_text, parse_mode=ParseMode.MARKDOWN)
            await self.admin_panel(update, context)
            return
        else:
            welcome_text = WELCOME_MESSAGE_USER.format(
                username=username,
                days_left=days_left,
                admin_username=ADMIN_USERNAME
            )
        
        await update.message.reply_text(welcome_text, parse_mode=ParseMode.MARKDOWN)
        
        keyboard = [
            [InlineKeyboardButton("🎯 লাইক নিন", callback_data=f"send_likes_{username}")],
            [InlineKeyboardButton("📊 স্ট্যাটাস", callback_data=f"status_{username}")],
            [InlineKeyboardButton("📖 নিয়মাবলী", callback_data="show_rules")],
            [InlineKeyboardButton("💬 সাপোর্ট", url=f"https://t.me/{ADMIN_USERNAME}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "📌 *দ্রুত অ্যাক্সেস:*\n\n"
            "নিচের বাটন ব্যবহার করে দ্রুত কাজ করুন।",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def show_dashboard(self, update: Update, context: ContextTypes.DEFAULT_TYPE, username: str):
        user_data = self.db.get_user(username)
        if not user_data:
            await update.message.reply_text("❌ ইউজার পাওয়া যায়নি!")
            return
        
        expiry = datetime.fromisoformat(user_data[8])
        days_left = (expiry - datetime.now()).days
        is_admin = user_data[6] == 1
        
        # Check cooldown
        can_like, message = self.db.can_user_like(username)
        
        if is_admin:
            user_type = "👑 অ্যাডমিন"
            cooldown_text = "♾️ আনলিমিটেড"
            uid_limit = "♾️ যেকোনো UID"
        else:
            user_type = "✅ ইউজার"
            if can_like:
                cooldown_text = "✅ প্রস্তুত"
            else:
                cooldown_text = f"⏳ {message}"
            uid_limit = "❌ শুধুমাত্র ১টি UID"
        
        last_uid = user_data[10] or "কোনটি নেই"
        
        dashboard = f"""
👤 *ইউজার ড্যাশবোর্ড*

📋 *একাউন্ট তথ্য:*
• ইউজারনেম: `{username}`
• টাইপ: {user_type}
• স্ট্যাটাস: {'✅ অ্যাকটিভ' if user_data[5] == 0 else '🚫 ব্যানড'}
• মেয়াদ বাকি: {days_left} দিন
• ডিভাইস: {'🔒 লক করা' if user_data[3] else '🔓 লক হয়নি'}

⏰ *লাইক স্ট্যাটাস:*
• স্ট্যাটাস: {cooldown_text}
• UID লিমিট: {uid_limit}
• শেষ UID: `{last_uid}`
• মোট লাইক: {user_data[12]} টি

📌 *কমান্ডসমূহ:*
/like <UID> - লাইক নিন (২৪ ঘন্টা পর পর)
/status - স্ট্যাটাস চেক করুন
/logout - লগআউট করুন
/help - নিয়মাবলী দেখুন
        """
        
        keyboard = [
            [InlineKeyboardButton("🎯 লাইক নিন", callback_data=f"send_likes_{username}")],
            [InlineKeyboardButton("📊 আমার স্ট্যাটাস", callback_data=f"status_{username}")],
            [InlineKeyboardButton("📖 নিয়মাবলী", callback_data="show_rules")]
        ]
        
        if is_admin:
            keyboard.append([InlineKeyboardButton("⚙️ অ্যাডমিন প্যানেল", callback_data="admin_panel")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(dashboard, parse_mode=ParseMode.MARKDOWN, reply_markup=reply_markup)
    
    async def show_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE, username: str, user_data: tuple):
        expiry = datetime.fromisoformat(user_data[8])
        days_left = (expiry - datetime.now()).days
        is_admin = user_data[6] == 1
        
        can_like, message = self.db.can_user_like(username)
        
        if is_admin:
            status_text = "♾️ আনলিমিটেড"
            uid_limit = "♾️ যেকোনো UID"
        elif can_like:
            status_text = "✅ প্রস্তুত"
            uid_limit = "❌ ১টি UID (২৪ ঘন্টায়)"
        else:
            status_text = f"⏳ {message}"
            uid_limit = "❌ ১টি UID (২৪ ঘন্টায়)"
        
        last_uid = user_data[10] or "কোনটি নেই"
        
        status_text_full = f"""
📊 *একাউন্ট স্ট্যাটাস*

👤 ইউজারনেম: `{username}`
🏷️ টাইপ: {'👑 অ্যাডমিন' if is_admin else '✅ ইউজার'}
📅 তৈরি: {datetime.fromisoformat(user_data[7]).strftime('%Y-%m-%d')}
⏰ মেয়াদ: {expiry.strftime('%Y-%m-%d')} ({days_left} দিন বাকি)
🔒 ডিভাইস লক: {'✅ হ্যাঁ' if user_data[3] else '❌ না'}

⏰ *লাইক স্ট্যাটাস:*
• স্ট্যাটাস: {status_text}
• UID লিমিট: {uid_limit}
• শেষ UID: `{last_uid}`
• মোট লাইক: {user_data[12]} টি
• শেষ লাইক: {user_data[9] or 'কখনো নেয়নি'}

🔐 *সিকিউরিটি স্ট্যাটাস:*
• ব্যান স্ট্যাটাস: {'🚫 ব্যান করা হয়েছে' if user_data[5] == 1 else '✅ ক্লিন'}

💡 *সাহায্য:* /help
        """
        await update.message.reply_text(status_text_full, parse_mode=ParseMode.MARKDOWN)
    
    async def send_likes(self, update: Update, context: ContextTypes.DEFAULT_TYPE, username: str, user_data: tuple):
        text = update.message.text
        parts = text.split()
        if len(parts) < 2:
            await update.message.reply_text(
                "❌ *ইউআইডি দিন!*\n\n"
                "ব্যবহার: `/like 834477231`",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        uid = parts[1].strip()
        
        if not uid.isdigit() or len(uid) < 5:
            await update.message.reply_text(
                "❌ *ভুল ইউআইডি!*\n\n"
                "ইউআইডি ৫ ডিজিটের বেশি হতে হবে।\n"
                "উদাহরণ: 834477231",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        # Check if admin (unlimited)
        is_admin = user_data[6] == 1
        
        if not is_admin:
            # ❌ সব ইউজারের জন্য ২৪ ঘন্টা কুলডাউন
            can_like, message = self.db.can_user_like(username)
            if not can_like:
                await update.message.reply_text(
                    f"❌ *কুলডাউন চলছে!*\n\n"
                    f"{message}\n\n"
                    f"⏰ শেষ লাইক: {user_data[9] or 'কখনো নেয়নি'}\n"
                    f"📱 শেষ UID: `{user_data[10] or 'কোনটি নেই'}`\n\n"
                    f"💡 *নিয়ম:* ২৪ ঘন্টা পর আবার চেষ্টা করুন।\n"
                    f"👑 *অ্যাডমিন:* ♾️ আনলিমিটেড",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
            
            # ❌ সব ইউজারের জন্য এক UID নিয়ম (২৪ ঘন্টায়)
            last_uid = user_data[10]
            if last_uid:
                await update.message.reply_text(
                    f"❌ *শুধুমাত্র একটি UID!*\n\n"
                    f"আপনি ইতিমধ্যে UID `{last_uid}` এ লাইক নিয়েছেন।\n"
                    f"২৪ ঘন্টায় শুধুমাত্র একটি UID তে লাইক নিতে পারবেন।\n\n"
                    f"📱 আপনার শেষ UID: `{last_uid}`\n"
                    f"⏰ পরবর্তী লাইক: ২৪ ঘন্টা পর\n\n"
                    f"👑 *অ্যাডমিন:* ♾️ আনলিমিটেড (কোনো নিয়ম নেই)",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
        
        # Send likes
        await update.message.reply_text(
            f"⏳ *লাইক পাঠানো হচ্ছে...*\n\n"
            f"UID: `{uid}`\n"
            f"টাইপ: {'♾️ আনলিমিটেড (অ্যাডমিন)' if is_admin else '⏰ ২৪ ঘন্টা কুলডাউন'}\n"
            f"{'✅ যেকোনো UID' if is_admin else '❌ ১টি UID (২৪ ঘন্টায়)'}",
            parse_mode=ParseMode.MARKDOWN
        )
        
        try:
            async with aiohttp.ClientSession() as session:
                api_url = API_URL.format(uid=uid)
                async with session.get(api_url) as response:
                    data = await response.json()
                    
                    if data.get('error'):
                        await update.message.reply_text(
                            f"❌ *ব্যর্থ!*\n\n"
                            f"Error: {data.get('message', 'Unknown error')}",
                            parse_mode=ParseMode.MARKDOWN
                        )
                        return
                    
                    # Update user data
                    self.db.update_like_time(username, uid)
                    
                    # Get updated user data
                    updated_user = self.db.get_user(username)
                    
                    # Success message
                    if is_admin:
                        success_text = f"""
✅ *লাইক সফলভাবে পাঠানো হয়েছে!* (অ্যাডমিন)

🎯 *UID:* `{uid}`
👤 *প্লেয়ার:* {data.get('PlayerNickname', 'Unknown')}
🎮 *লেভেল:* {data.get('PlayerLevel', 'N/A')}
🌍 *রিজিওন:* {data.get('PlayerRegion', 'N/A')}

📊 *আপডেটেড স্ট্যাটাস:*
• মোট লাইক: {updated_user[12]} টি
• শেষ UID: `{uid}`

👑 *অ্যাডমিন সুবিধা:* ♾️ আনলিমিটেড
• কোনো কুলডাউন নেই
• যেকোনো UID তে লাইক নিতে পারবেন
                        """
                    else:
                        success_text = f"""
✅ *লাইক সফলভাবে পাঠানো হয়েছে!*

🎯 *UID:* `{uid}`
👤 *প্লেয়ার:* {data.get('PlayerNickname', 'Unknown')}
🎮 *লেভেল:* {data.get('PlayerLevel', 'N/A')}
🌍 *রিজিওন:* {data.get('PlayerRegion', 'N/A')}

📊 *আপডেটেড স্ট্যাটাস:*
• মোট লাইক: {updated_user[12]} টি
• শেষ UID: `{uid}`

⏰ *পরবর্তী লাইক:* ২৪ ঘন্টা পর
❌ *নিয়ম:* শুধুমাত্র একটি UID (২৪ ঘন্টায়)

💡 *মনে রাখবেন:* ২৪ ঘন্টা পর আবার লাইক নিতে পারবেন!
👑 *অ্যাডমিন:* ♾️ আনলিমিটেড
                        """
                    await update.message.reply_text(success_text, parse_mode=ParseMode.MARKDOWN)
                    
        except Exception as e:
            await update.message.reply_text(
                f"❌ *নেটওয়ার্ক এরর!*\n\n"
                f"Error: {str(e)}\n\n"
                "অনুগ্রহ করে আবার চেষ্টা করুন।",
                parse_mode=ParseMode.MARKDOWN
            )
    
    def generate_device_id(self, user) -> str:
        data = f"{user.id}{user.username}{user.first_name}{user.last_name}{time.time()}"
        return hashlib.sha256(data.encode()).hexdigest()[:32]
    
    # ==========================================
    # ADMIN COMMANDS
    # ==========================================
    async def admin_panel(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if str(user.id) != str(ADMIN_ID) and user.username != ADMIN_USERNAME:
            await update.message.reply_text("❌ *অ্যাক্সেস ডিনাই!*\n\nআপনি অ্যাডমিন নন।")
            return
        
        total, active, banned, admin_count = self.db.get_stats()
        auto_uids = self.db.get_auto_uids()
        
        panel = f"""
👑 *অ্যাডমিন প্যানেল*

📊 *স্ট্যাটিস্টিক্স:*
• মোট ইউজার: {total}
• অ্যাকটিভ: {active}
• ব্যানড: {banned}
• অ্যাডমিন: {admin_count}
• অটো-লাইক ইউআইডি: {len(auto_uids)}

━━━━━━━━━━━━━━━━━━━━━
⚡ *অ্যাডমিন সুবিধা:*
━━━━━━━━━━━━━━━━━━━━━
✅ ♾️ আনলিমিটেড লাইক
✅ যেকোনো UID তে লাইক
✅ কোনো কুলডাউন নেই
✅ কোনো UID লিমিট নেই

━━━━━━━━━━━━━━━━━━━━━
🔧 *অ্যাডমিন কমান্ড:*
━━━━━━━━━━━━━━━━━━━━━
/panel - অ্যাডমিন প্যানেল
/adduser - নতুন ইউজার তৈরি
/viewusers - সব ইউজার দেখুন
/banuser - ইউজার ব্যান করুন
/unbanuser - ইউজার আনব্যান করুন
/extend - ইউজার এক্সটেন্ড করুন
/addauto - অটো-লাইক ইউআইডি যোগ করুন
/removeauto - অটো-লাইক ইউআইডি রিমুভ করুন
/resetcooldown - কুলডাউন রিসেট করুন

📌 *অটো-লাইক ইউআইডি:*
{', '.join(auto_uids) if auto_uids else 'কোনটি নেই'}
        """
        
        keyboard = [
            [InlineKeyboardButton("👥 ইউজার লিস্ট", callback_data="admin_view_users")],
            [InlineKeyboardButton("➕ ইউজার তৈরি", callback_data="admin_add_user")],
            [InlineKeyboardButton("🚫 ব্যান লিস্ট", callback_data="admin_ban_list")],
            [InlineKeyboardButton("🤖 অটো-লাইক সেটিংস", callback_data="admin_auto_settings")],
            [InlineKeyboardButton("🔄 কুলডাউন রিসেট", callback_data="admin_reset_cooldown")],
            [InlineKeyboardButton("📊 সম্পূর্ণ স্ট্যাটস", callback_data="admin_stats")]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(panel, parse_mode=ParseMode.MARKDOWN, reply_markup=reply_markup)
    
    async def add_user(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if str(update.effective_user.id) != str(ADMIN_ID):
            return
        
        try:
            args = context.args
            if len(args) < 2:
                await update.message.reply_text(
                    "❌ *ব্যবহার:* /adduser <username> <password>\n\n"
                    "উদাহরণ: /adduser user123 pass456",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
            
            username, password = args[0], args[1]
            
            device_id = hashlib.sha256(f"{username}{time.time()}".encode()).hexdigest()[:32]
            
            if self.db.add_user(username, password, str(update.effective_user.id), device_id, is_admin=0):
                await update.message.reply_text(
                    f"✅ *ইউজার তৈরি হয়েছে!*\n\n"
                    f"ইউজারনেম: `{username}`\n"
                    f"পাসওয়ার্ড: `{password}`\n"
                    f"টাইপ: ✅ ইউজার\n\n"
                    f"📌 *নিয়ম:*\n"
                    f"• ২৪ ঘন্টা পর পর ১০০ লাইক\n"
                    f"• শুধুমাত্র একটি UID (২৪ ঘন্টায়)\n"
                    f"• মেয়াদ: ৩০ দিন",
                    parse_mode=ParseMode.MARKDOWN
                )
            else:
                await update.message.reply_text("❌ *ইউজার ইতিমধ্যে আছে!*")
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)}")
    
    async def view_users(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if str(update.effective_user.id) != str(ADMIN_ID):
            return
        
        users = self.db.get_all_users()
        if not users:
            await update.message.reply_text("📋 *কোনো ইউজার নেই.*")
            return
        
        user_list = "👥 *ইউজার লিস্ট*\n\n"
        for username, is_banned, is_admin, expires_at, total_likes, last_like, last_uid in users:
            if is_admin == 1:
                user_list += f"👑 `{username}` - অ্যাডমিন - ♾️ আনলিমিটেড\n"
                continue
            status = "🚫 ব্যান" if is_banned else "✅ অ্যাকটিভ"
            days_left = (datetime.fromisoformat(expires_at) - datetime.now()).days
            user_list += f"• `{username}` - {status} - {days_left} দিন - {total_likes} লাইক - শেষ UID: `{last_uid or 'N/A'}`\n"
        
        if len(user_list) > 4000:
            user_list = user_list[:4000] + "..."
        
        await update.message.reply_text(user_list, parse_mode=ParseMode.MARKDOWN)
    
    async def ban_user_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if str(update.effective_user.id) != str(ADMIN_ID):
            return
        
        try:
            args = context.args
            if len(args) < 1:
                await update.message.reply_text(
                    "❌ *ব্যবহার:* /banuser <username> <reason>",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
            
            username = args[0]
            reason = " ".join(args[1:]) if len(args) > 1 else "No reason"
            
            self.db.ban_user(username, reason, str(update.effective_user.id))
            await update.message.reply_text(
                f"✅ *ইউজার ব্যান করা হয়েছে!*\n\n"
                f"ইউজারনেম: `{username}`\n"
                f"কারণ: {reason}",
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)}")
    
    async def unban_user_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if str(update.effective_user.id) != str(ADMIN_ID):
            return
        
        try:
            args = context.args
            if len(args) < 1:
                await update.message.reply_text(
                    "❌ *ব্যবহার:* /unbanuser <username>",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
            
            username = args[0]
            self.db.unban_user(username)
            await update.message.reply_text(
                f"✅ *ইউজার আনব্যান করা হয়েছে!*\n\n"
                f"ইউজারনেম: `{username}`",
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)}")
    
    async def extend_user_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if str(update.effective_user.id) != str(ADMIN_ID):
            return
        
        try:
            args = context.args
            if len(args) < 2:
                await update.message.reply_text(
                    "❌ *ব্যবহার:* /extend <username> <days>",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
            
            username, days = args[0], int(args[1])
            if self.db.extend_user(username, days):
                await update.message.reply_text(
                    f"✅ *ইউজার এক্সটেন্ড করা হয়েছে!*\n\n"
                    f"ইউজারনেম: `{username}`\n"
                    f"দিন যোগ: {days}",
                    parse_mode=ParseMode.MARKDOWN
                )
            else:
                await update.message.reply_text("❌ *ইউজার পাওয়া যায়নি!*")
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)}")
    
    async def add_auto_uid_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if str(update.effective_user.id) != str(ADMIN_ID):
            return
        
        try:
            args = context.args
            if len(args) < 1:
                await update.message.reply_text(
                    "❌ *ব্যবহার:* /addauto <uid>",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
            
            uid = args[0]
            if self.db.add_auto_uid(uid, str(update.effective_user.id)):
                await update.message.reply_text(
                    f"✅ *ইউআইডি অটো-লাইকে যোগ করা হয়েছে!*\n\n"
                    f"UID: `{uid}`\n"
                    f"প্রতিদিন ৫:০০ AM এ অটো-লাইক পাবে।",
                    parse_mode=ParseMode.MARKDOWN
                )
            else:
                await update.message.reply_text("❌ *ইউআইডি ইতিমধ্যে আছে!*")
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)}")
    
    async def remove_auto_uid_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if str(update.effective_user.id) != str(ADMIN_ID):
            return
        
        try:
            args = context.args
            if len(args) < 1:
                await update.message.reply_text(
                    "❌ *ব্যবহার:* /removeauto <uid>",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
            
            uid = args[0]
            self.db.remove_auto_uid(uid)
            await update.message.reply_text(
                f"✅ *ইউআইডি অটো-লাইক থেকে রিমুভ করা হয়েছে!*\n\n"
                f"UID: `{uid}`",
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)}")
    
    async def ban_list_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if str(update.effective_user.id) != str(ADMIN_ID):
            return
        
        ban_list = self.db.get_ban_list()
        if not ban_list:
            await update.message.reply_text("📋 *কোনো ব্যানড ইউজার নেই.*")
            return
        
        ban_text = "🚫 *ব্যান লিস্ট*\n\n"
        for username, reason, banned_by, banned_at in ban_list[:20]:
            ban_text += f"• `{username}` - {reason}\n  ব্যান করেছেন: {banned_by}\n  সময়: {banned_at[:10]}\n\n"
        
        if len(ban_text) > 4000:
            ban_text = ban_text[:4000] + "..."
        
        await update.message.reply_text(ban_text, parse_mode=ParseMode.MARKDOWN)
    
    async def reset_cooldown_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if str(update.effective_user.id) != str(ADMIN_ID):
            return
        
        try:
            args = context.args
            if len(args) < 1:
                await update.message.reply_text(
                    "❌ *ব্যবহার:* /resetcooldown <username>",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
            
            username = args[0]
            self.db.reset_cooldown(username)
            await update.message.reply_text(
                f"✅ *কুলডাউন রিসেট করা হয়েছে!*\n\n"
                f"ইউজারনেম: `{username}`\n"
                f"এখন ইউজার লাইক নিতে পারবে।\n\n"
                f"📌 *নোট:* ইউজার আবার ২৪ ঘন্টা কুলডাউন পাবে।",
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)}")
    
    async def handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        
        data = query.data
        user = update.effective_user
        
        if data == "show_rules":
            await self.help(update, context)
            return
        
        if data.startswith("send_likes_"):
            await query.edit_message_text(
                "🎯 *লাইক নিন*\n\n"
                "ব্যবহার: `/like <UID>`\n"
                "উদাহরণ: `/like 834477231`\n\n"
                "⏰ *নিয়ম:*\n"
                "• ২৪ ঘন্টা পর পর লাইক নিতে পারবেন\n"
                "• শুধুমাত্র একটি UID (২৪ ঘন্টায়)\n"
                "• 👑 অ্যাডমিন: ♾️ আনলিমিটেড",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        if data.startswith("status_"):
            username = data.replace("status_", "")
            user_data = self.db.get_user(username)
            if user_data:
                await self.show_status(update, context, username, user_data)
            return
        
        # Admin callbacks
        if data == "admin_panel":
            await self.admin_panel(update, context)
            return
        
        if data == "admin_view_users":
            await self.view_users(update, context)
            return
        
        if data == "admin_add_user":
            await query.edit_message_text(
                "➕ *নতুন ইউজার তৈরি*\n\n"
                "ব্যবহার: `/adduser <username> <password>`\n"
                "উদাহরণ: `/adduser user123 pass456`\n\n"
                "📌 *নতুন ইউজার পাবে:*\n"
                "• ২৪ ঘন্টা পর পর ১০০ লাইক\n"
                "• শুধুমাত্র একটি UID (২৪ ঘন্টায়)",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        if data == "admin_ban_list":
            await self.ban_list_command(update, context)
            return
        
        if data == "admin_auto_settings":
            auto_uids = self.db.get_auto_uids()
            await query.edit_message_text(
                f"🤖 *অটো-লাইক সেটিংস*\n\n"
                f"অ্যাকটিভ ইউআইডি: {len(auto_uids)}\n"
                f"ইউআইডি: {', '.join(auto_uids) if auto_uids else 'কোনটি নেই'}\n\n"
                f"কমান্ড:\n"
                f"/addauto <uid> - ইউআইডি যোগ করুন\n"
                f"/removeauto <uid> - ইউআইডি রিমুভ করুন",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        if data == "admin_stats":
            total, active, banned, admin_count = self.db.get_stats()
            auto_uids = self.db.get_auto_uids()
            await query.edit_message_text(
                f"📊 *সম্পূর্ণ স্ট্যাটিস্টিক্স*\n\n"
                f"মোট ইউজার: {total}\n"
                f"অ্যাকটিভ: {active}\n"
                f"ব্যানড: {banned}\n"
                f"অ্যাডমিন: {admin_count}\n"
                f"অটো-লাইক ইউআইডি: {len(auto_uids)}\n\n"
                f"👑 *অ্যাডমিন:* ♾️ আনলিমিটেড\n"
                f"📌 *ইউজার:* ২৪ ঘন্টা - ১টি UID\n\n"
                f"অ্যাডমিন: @{ADMIN_USERNAME}",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        if data == "admin_reset_cooldown":
            await query.edit_message_text(
                "🔄 *কুলডাউন রিসেট*\n\n"
                "ব্যবহার: `/resetcooldown <username>`\n"
                "উদাহরণ: `/resetcooldown user123`\n\n"
                "📌 *নোট:* ইউজার আবার ২৪ ঘন্টা কুলডাউন পাবে।",
                parse_mode=ParseMode.MARKDOWN
            )
            return
    
    async def logout(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        user_data = self.db.get_user_by_telegram(str(user.id))
        if user_data:
            self.db.update_device_id(user_data[1], None)
            await update.message.reply_text(
                "✅ *লগআউট সফল!*\n\n"
                "আপনার ডিভাইস লক রিমুভ করা হয়েছে।\n"
                "আবার লগইন করতে /login ব্যবহার করুন।",
                parse_mode=ParseMode.MARKDOWN
            )
        else:
            await update.message.reply_text(
                "❌ *লগইন করা হয়নি!*\n\n"
                "/login ব্যবহার করুন।",
                parse_mode=ParseMode.MARKDOWN
            )
    
    async def auto_like_scheduler(self):
        while self.is_running:
            try:
                now = datetime.now(TIMEZONE)
                target_hour = 5
                target_minute = random.randint(0, 2)
                
                next_run = now.replace(hour=target_hour, minute=target_minute, second=0, microsecond=0)
                if now >= next_run:
                    next_run = next_run + timedelta(days=1)
                
                wait_seconds = (next_run - now).total_seconds()
                wait_seconds += random.randint(-30, 30)
                wait_seconds = max(60, wait_seconds)
                
                await asyncio.sleep(wait_seconds)
                await self.process_auto_likes()
                await asyncio.sleep(30)
                
            except Exception as e:
                logging.error(f"Auto-like scheduler error: {e}")
                await asyncio.sleep(60)
    
    async def process_auto_likes(self):
        auto_uids = self.db.get_auto_uids()
        if not auto_uids:
            return
        
        logging.info(f"Starting auto-likes for {len(auto_uids)} UIDs")
        
        for uid in auto_uids:
            try:
                async with aiohttp.ClientSession() as session:
                    api_url = API_URL.format(uid=uid)
                    async with session.get(api_url) as response:
                        data = await response.json()
                        if not data.get('error'):
                            logging.info(f"Auto-like success for UID: {uid}")
                        else:
                            logging.warning(f"Auto-like failed for UID: {uid}")
            except Exception as e:
                logging.error(f"Auto-like error for UID {uid}: {e}")
            
            await asyncio.sleep(random.randint(2, 5))
        
        logging.info("Auto-likes processing completed")
    
    def setup(self):
        self.app = ApplicationBuilder().token(self.token).build()
        
        # Command handlers
        self.app.add_handler(CommandHandler("start", self.start))
        self.app.add_handler(CommandHandler("help", self.help))
        self.app.add_handler(CommandHandler("login", self.login))
        self.app.add_handler(CommandHandler("status", self.handle_message))
        self.app.add_handler(CommandHandler("like", self.handle_message))
        self.app.add_handler(CommandHandler("send", self.handle_message))
        self.app.add_handler(CommandHandler("logout", self.logout))
        
        # Admin commands
        self.app.add_handler(CommandHandler("panel", self.admin_panel))
        self.app.add_handler(CommandHandler("adduser", self.add_user))
        self.app.add_handler(CommandHandler("viewusers", self.view_users))
        self.app.add_handler(CommandHandler("banuser", self.ban_user_command))
        self.app.add_handler(CommandHandler("unbanuser", self.unban_user_command))
        self.app.add_handler(CommandHandler("extend", self.extend_user_command))
        self.app.add_handler(CommandHandler("addauto", self.add_auto_uid_command))
        self.app.add_handler(CommandHandler("removeauto", self.remove_auto_uid_command))
        self.app.add_handler(CommandHandler("banlist", self.ban_list_command))
        self.app.add_handler(CommandHandler("resetcooldown", self.reset_cooldown_command))
        
        # Callback handlers
        self.app.add_handler(CallbackQueryHandler(self.handle_login_callback, pattern="login_start"))
        self.app.add_handler(CallbackQueryHandler(self.handle_callback))
        
        # Message handler
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
    
    def run(self):
        print("🔥 Starting FF Likes Ultimate Bot...")
        print(f"👑 Admin: @{ADMIN_USERNAME}")
        print(f"🔑 Admin Password: {ADMIN_PASSWORD}")
        print(f"⏰ User Cooldown: 24 hours")
        print(f"📌 User Limit: 1 UID per 24 hours")
        print(f"♾️ Admin: Unlimited")
        print("=" * 50)
        
        self.setup()
        self.is_running = True
        
        # ✅ ফিক্স: asyncio ইভেন্ট লুপে auto_scheduler রান করা
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self.auto_task = loop.create_task(self.auto_like_scheduler())
        
        # Start bot
        self.app.run_polling(allowed_updates=Update.ALL_TYPES)

# ============================================
# MAIN EXECUTION
# ============================================
if __name__ == "__main__":
    logging.basicConfig(
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        level=logging.INFO
    )
    
    bot = FFLikesBot(TOKEN)
    bot.run()