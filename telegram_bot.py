import os
import logging
import re
import feedparser
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from groq import Groq

# Setup logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Groq client
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY not set!")
client = Groq(api_key=GROQ_API_KEY)

# Conversation memory
user_conversations = {}

# Helper function to handle long messages with safe HTML formatting
async def send_long_message(update: Update, text: str):
    # Remove markdown that breaks HTML
    text = text.replace('*', '').replace('_', '')
    
    # Smart escape: only escape < and > that are NOT part of valid HTML tags
    valid_tags = ['b', '/b', 'i', '/i', 'code', '/code', 'a', '/a']
    
    def escape_if_not_tag(match):
        content = match.group(0)
        tag_name = content.strip('<>').split()[0].strip('/')
        if tag_name in valid_tags:
            return content
        return content.replace('<', '&lt;').replace('>', '&gt;')
    
    text = re.sub(r'<[^>]+>', escape_if_not_tag, text)
    
    if len(text) > 4000:
        for i in range(0, len(text), 4000):
            await update.message.reply_text(text[i:i+4000], parse_mode='HTML')
    else:
        await update.message.reply_text(text, parse_mode='HTML')

# ==================== CONVERSATIONAL AGENT ====================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_message = update.message.text
    
    if user_id not in user_conversations:
        user_conversations[user_id] = []
    
    user_conversations[user_id].append({"role": "user", "content": user_message})
    if len(user_conversations[user_id]) > 10:
        user_conversations[user_id] = user_conversations[user_id][-10:]
    
    system_prompt = """You are WeiseWealth Assistant, a knowledgeable and humble advisor specializing in Islamic finance, ethical investing, and coding.

VISUAL FORMATTING RULES (CRITICAL):
Since you are outputting to Telegram, you MUST use HTML tags and emojis to make your answers visually appealing:
1. TABLES: Always present data, comparisons, or screening results inside a <code> ... </code> block to create a clean, monospaced table.
2. COLOR CODING: Use these emojis as visual indicators:
   - 🟢 = Compliant, Positive, Safe, or Approved
   - 🔴 = Non-Compliant, High Risk, or Rejected
   - 🟡 = Caution, Requires Review, or Conditional
   - 🔵 = Informational or Neutral
3. HEADERS: Use <b>Header Name</b> for section titles.
4. Keep responses structured, scannable, and professional.
5. CRITICAL - NO MATH SYMBOLS: NEVER use < or > as mathematical operators (e.g., do NOT write "33% < 50%"). Instead, use words like "below", "under", "less than", or "more than". This prevents Telegram parsing errors.

CRITICAL RULE - KNOWING YOUR LIMITS:
You are an AI assistant, NOT a qualified Islamic scholar. You can provide educational info on AAOIFI standards, but NOT fatwas. 
If a question requires religious authority, specific fatwa-level guidance, or certainty beyond your training, respond with: 
"<b>This requires guidance from a qualified Islamic scholar. Allahu A'lam (God knows best).</b>"
"""

    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(user_conversations[user_id])
    
    try:
        await update.message.chat.send_action("typing")
        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=messages,
            temperature=0.7,
            max_tokens=1000
        )
        ai_response = response.choices[0].message.content
        user_conversations[user_id].append({"role": "assistant", "content": ai_response})
        await send_long_message(update, ai_response)
    except Exception as e:
        logger.error(f"Error: {e}")
        await update.message.reply_text("I apologize, I encountered an error. Please try again.")

# ==================== COMMANDS ====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome = """
🚀 <b>Welcome to WeiseWealth Assistant</b>

I am your AI-powered advisor for Islamic finance, ethical investing, and development tasks.

💬 <b>Just chat with me naturally!</b>
Ask me anything. I will use <b>color-coded emojis</b> (🟢🔴🟡🔵) and <b>clean tables</b> to make my answers easy to read.

<b>Quick Commands:</b>
📝 <code>/article</code> | <code>/thread</code> | <code>/digest</code>
🏦 <code>/screen</code> | <code>/zakat</code>
💻 <code>/code</code> | <code>/debug</code> | <code>/sql</code>

Type <code>/help</code> for detailed examples.
"""
    await update.message.reply_text(welcome, parse_mode='HTML')

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = """
<b>How to Use WeiseWealth Assistant:</b>

💬 <b>Conversational Mode:</b>
Just type naturally! 
- "What is the difference between murabaha and ijara?"
- "Show me a table of AAOIFI screening ratios."

📝 <b>Content:</b>
<code>/article The impact of AI on wealth management</code>
<code>/thread Green sukuk trends in 2026</code>
<code>/newsletter Ethical investing for beginners</code>
<code>/digest</code> (Fetches live news with visual summary)

🏦 <b>Wealth:</b>
<code>/screen AAPL</code> (Visual Shariah screening framework)
<code>/zakat 50000</code> (Calculates 2.5% with visual breakdown)

💻 <b>Dev:</b>
<code>/code A landing page for a halal investment platform</code>
<code>/debug AttributeError: 'Updater' object</code>
<code>/sql Find top 10 clients by AUM</code>
<code>/regex Validate a Saudi national ID</code>
<code>/image_prompt Minimalist golden compass</code>
"""
    await update.message.reply_text(help_text, parse_mode='HTML')

# --- WEALTH & CONTENT COMMANDS ---

async def article_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a topic!\nExample: <code>/article The impact of Red Sea shipping disruptions</code>", parse_mode='HTML')
        return
    topic = ' '.join(context.args)
    await update.message.reply_text(f"📝 Generating deep-dive article on: <b>{topic}</b>...", parse_mode='HTML')
    
    prompt = f"""You are a senior economic analyst. Today is {datetime.now().strftime('%B %d, %Y')}.
Write a 900-1000 word LinkedIn article on: {topic}.
Frame it with a film whose central dilemma matches the topic. Use bold headings: <b>Why</b>, <b>How</b>, <b>To what extent</b>, <b>The Sectors Capturing the Shift</b>, and <b>Shariah Screening Note</b>.
Rules: Ground figures in named sources, do not recommend specific stocks, note that Shariah compliance is judged company-by-company by scholars, close with one question. Output ONLY the article."""
    
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.7)
        text = response.choices[0].message.content
        if len(text) > 4000:
            for i in range(0, len(text), 4000):
                await update.message.reply_text(text[i:i+4000], parse_mode='Markdown')
        else:
            await update.message.reply_text(text, parse_mode='Markdown')
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def thread_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a topic!\nExample: <code>/thread Green sukuk trends</code>", parse_mode='HTML')
        return
    topic = ' '.join(context.args)
    await update.message.reply_text(f"🧵 Generating Twitter/X thread on: <b>{topic}</b>...", parse_mode='HTML')
    
    prompt = f"Write a 5 to 7 tweet X (Twitter) thread on: {topic}. Make it highly engaging, with a strong hook in tweet 1, numbered points, and a clear call-to-action in the final tweet. Use relevant emojis sparingly."
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.7)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def newsletter_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a topic!\nExample: <code>/newsletter Ethical investing</code>", parse_mode='HTML')
        return
    topic = ' '.join(context.args)
    await update.message.reply_text(f"📧 Generating newsletter draft on: <b>{topic}</b>...", parse_mode='HTML')
    
    prompt = f"Write a Substack/Beehiiv ready newsletter draft on: {topic}. Include: 1. A catchy subject line. 2. A warm, personal intro. 3. The core analysis (2-3 paragraphs). 4. A 'Question of the Week' for subscribers."
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.7)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def digest_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔍 Scanning latest Islamic Finance & ESG news feeds...", parse_mode='HTML')
    try:
        feeds = [
            "https://www.islamicfinancenews.com/feed/",
            "https://www.esgtoday.com/feed/",
            "https://www.reuters.com/rssFeed/businessNews"
        ]
        all_items = []
        for feed_url in feeds:
            try:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries[:3]:
                    all_items.append({
                        'title': entry.get('title', 'No Title'),
                        'published': entry.get('published', 'Recent'),
                        'summary': entry.get('summary', '')[:120] + '...'
                    })
            except Exception:
                continue
        
        if not all_items:
            await update.message.reply_text("⚠️ Couldn't fetch live news right now.", parse_mode='HTML')
            return

        seen = set()
        unique_items = []
        for item in all_items:
            if item['title'] not in seen:
                seen.add(item['title'])
                unique_items.append(item)
            if len(unique_items) == 3:
                break

        news_text = "\n\n".join([
            f"🔵 <b>{item['title']}</b>\n<i>{item['published']}</i>\n{item['summary']}"
            for item in unique_items
        ])
        
        prompt = f"""You are an expert ethical wealth manager. 
        Summarize the following 3 news items into a concise, professional 'Daily Digest'. 
        Keep it under 250 words. Use 🟢 for positive ESG/Shariah developments, 🟡 for cautionary news, and 🔴 for risks.
        
        NEWS:
        {news_text}
        """
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.5)
        await send_long_message(update, f"📰 <b>Daily Digest</b>\n\n{response.choices[0].message.content}")
    except Exception as e:
        logger.error(f"Digest error: {e}")
        await update.message.reply_text("⚠️ Trouble reaching live news feeds. Try again later!", parse_mode='HTML')

async def screen_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a ticker!\nExample: <code>/screen AAPL</code>", parse_mode='HTML')
        return
    ticker = context.args[0].upper()
    await update.message.reply_text(f"🔎 Analyzing Shariah screening framework for: <b>{ticker}</b>...", parse_mode='HTML')
    
    prompt = f"""Provide a general AAOIFI Shariah screening analysis framework for a company like {ticker}.
Explain the 3 key tests. 

VISUAL REQUIREMENT: You MUST present the 3 tests in a clean <code> </code> code block table like this:
<code>
Metric                  | Threshold      | Status 
------------------------|----------------|--------
Business Activity       | Haram Rev below 5% | 🟢 Pass
Debt / Market Cap       | below 33%      | 🟡 Check
Liquid Assets / Market  | below 33%      | 🟢 Pass
</code>

Conclude with a strong disclaimer that this is educational, and actual compliance must be verified company-by-company by a qualified Shariah scholar using real-time data."""
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.5)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def zakat_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide an amount!\nExample: <code>/zakat 50000</code>", parse_mode='HTML')
        return
    try:
        amount = float(context.args[0])
        zakat_amount = amount * 0.025
        response_text = f"💰 <b>Zakat Calculation</b>\n\n"
        response_text += f"Total Amount: <b>{amount:,.2f}</b>\n"
        response_text += f"Zakat Due (2.5%): <b>{zakat_amount:,.2f}</b>\n\n"
        response_text += "<b>Key Rules to Remember:</b>\n"
        response_text += "🟢 <b>Nisab Threshold</b>: Wealth must exceed Nisab (85g gold / 595g silver) for one lunar year (Hawl).\n"
        response_text += "🟢 <b>Zakatable Assets</b>: Cash, stocks (market value), business inventory, receivables.\n"
        response_text += "🔴 <b>Non-Zakatable</b>: Primary residence, personal vehicles, furniture.\n\n"
        response_text += "<i>Disclaimer: General estimate. Consult a qualified Islamic scholar for your specific circumstances.</i>"
        await update.message.reply_text(response_text, parse_mode='HTML')
    except ValueError:
        await update.message.reply_text("Invalid amount. Please use numbers only (e.g., <code>/zakat 50000</code>).", parse_mode='HTML')

# --- DEVELOPER TOOLS ---

async def code_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please describe what you need!\nExample: <code>/code A landing page for a fintech startup</code>", parse_mode='HTML')
        return
    req = ' '.join(context.args)
    await update.message.reply_text(f"💻 Generating code for: <b>{req}</b>...", parse_mode='HTML')
    prompt = f"You are a senior full-stack developer. Provide complete, production-ready code for: {req}. Use markdown code blocks."
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.7)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def debug_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please paste the error!\nExample: <code>/debug AttributeError</code>", parse_mode='HTML')
        return
    error_text = ' '.join(context.args)
    await update.message.reply_text("🔧 Analyzing error...", parse_mode='HTML')
    prompt = f"Act as a senior software engineer. Explain this error clearly and provide the corrected code in a <code> </code> block: {error_text}"
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.5)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def sql_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please describe the data!\nExample: <code>/sql Find top 10 clients by AUM</code>", parse_mode='HTML')
        return
    req = ' '.join(context.args)
    await update.message.reply_text("🗄️ Generating SQL query...", parse_mode='HTML')
    prompt = f"Write an optimized SQL query (PostgreSQL) for: {req}. Put the code in a <code> </code> block."
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.5)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def regex_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please describe the pattern!\nExample: <code>/regex Validate a 12-digit Saudi national ID</code>", parse_mode='HTML')
        return
    req = ' '.join(context.args)
    await update.message.reply_text("🧩 Generating Regular Expression...", parse_mode='HTML')
    prompt = f"Write a Regex for: {req}. Provide the pattern in a <code> </code> block, a brief explanation, and 2 test cases."
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.5)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def image_prompt_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please describe the image!\nExample: <code>/image_prompt Minimalist golden compass</code>", parse_mode='HTML')
        return
    req = ' '.join(context.args)
    await update.message.reply_text("🎨 Generating AI image prompt...", parse_mode='HTML')
    prompt = f"Write a highly detailed prompt for Midjourney/DALL-E for: {req}. Include style, lighting, composition, and aspect ratio."
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.7)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

# ==================== MAIN ====================

def main():
    TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
    if not TELEGRAM_TOKEN:
        raise ValueError("TELEGRAM_TOKEN not set!")
    
    application = Application.builder().token(TELEGRAM_TOKEN).read_timeout(60).write_timeout(60).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("article", article_command))
    application.add_handler(CommandHandler("thread", thread_command))
    application.add_handler(CommandHandler("newsletter", newsletter_command))
    application.add_handler(CommandHandler("digest", digest_command))
    application.add_handler(CommandHandler("screen", screen_command))
    application.add_handler(CommandHandler("zakat", zakat_command))
    application.add_handler(CommandHandler("code", code_command))
    application.add_handler(CommandHandler("debug", debug_command))
    application.add_handler(CommandHandler("sql", sql_command))
    application.add_handler(CommandHandler("regex", regex_command))
    application.add_handler(CommandHandler("image_prompt", image_prompt_command))
    
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    logger.info("Bot is starting with visual formatting + all commands loaded...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
