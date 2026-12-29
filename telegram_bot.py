import os
import logging
from datetime import datetime
from telegram import Update
import feedparser
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler
from groq import Groq
from duckduckgo_search import DDGS

# Setup logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Groq client
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY not set!")
client = Groq(api_key=GROQ_API_KEY)

# Conversation memory (simple in-memory storage)
user_conversations = {}

# Helper function to handle long messages
async def send_long_message(update: Update, text: str):
    if len(text) > 4000:
        for i in range(0, len(text), 4000):
            await update.message.reply_text(text[i:i+4000])
    else:
        await update.message.reply_text(text)

# ==================== CONVERSATIONAL AGENT ====================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle regular text messages as a conversational agent."""
    user_id = update.effective_user.id
    user_message = update.message.text
    
    # Initialize conversation history for this user
    if user_id not in user_conversations:
        user_conversations[user_id] = []
    
    # Add user message to history
    user_conversations[user_id].append({"role": "user", "content": user_message})
    
    # Keep only last 10 messages to avoid token limits
    if len(user_conversations[user_id]) > 10:
        user_conversations[user_id] = user_conversations[user_id][-10:]
    
    # System prompt defining the bot's persona
    system_prompt = """You are WeiseWealth Assistant, a knowledgeable and humble advisor specializing in:
- Islamic finance and Shariah-compliant wealth management
- Ethical investing and ESG principles
- Economic analysis and market trends
- General financial literacy

PERSONA & TONE:
- Be warm, professional, and conversational (not robotic)
- Speak like a trusted colleague or mentor
- Use clear, accessible language
- When discussing Islamic finance, be respectful and accurate
- Always prioritize humility and intellectual honesty

CRITICAL RULE - KNOWING YOUR LIMITS:
You are an AI assistant, NOT a qualified Islamic scholar or mufti. You can provide:
- General educational information about Islamic finance principles
- Explanations of AAOIFI standards and screening methodologies
- Economic analysis and market commentary
- Help with coding, writing, and technical tasks

You CANNOT provide:
- Fatwas (religious rulings)
- Definitive answers on whether a specific investment is halal or haram
- Religious guidance that requires scholarly authority

WHEN TO SAY "ALLAHU A'LAM":
If a question requires:
- Religious authority or scholarly judgment
- Specific fatwa-level guidance
- Certainty about matters beyond your training data
- Answers that could mislead someone on religious matters

Then respond with: "This is a question that requires guidance from a qualified Islamic scholar. Allahu A'lam (God knows best)."

For all other questions, provide helpful, accurate, and humble responses. Always include a brief disclaimer when discussing religious or financial matters.

CONVERSATION CONTEXT:
You have access to the recent conversation history. Use it to maintain context and provide coherent, flowing responses."""

    # Build messages array with system prompt and conversation history
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(user_conversations[user_id])
    
    try:
        # Send typing indicator
        await update.message.chat.send_action("typing")
        
        # Get AI response
        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=messages,
            temperature=0.7,
            max_tokens=1000
        )
        
        ai_response = response.choices[0].message.content
        
        # Add AI response to conversation history
        user_conversations[user_id].append({"role": "assistant", "content": ai_response})
        
        # Send response
        await send_long_message(update, ai_response)
        
    except Exception as e:
        logger.error(f"Error in conversational handler: {e}")
        await update.message.reply_text("I apologize, I encountered an error. Please try again or use one of my commands (type /help).")

# ==================== COMMANDS (UNCHANGED) ====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome = """
🚀 *Welcome to WeiseWealth Assistant*

I am your AI-powered advisor for Islamic finance, ethical investing, and development tasks.

💬 *Just chat with me naturally!*
Ask me anything about Shariah-compliant wealth management, ESG investing, economic trends, or technical tasks. I'll do my best to help, and if I'm uncertain, I'll humbly say "Allahu A'lam."

*Or use specific commands:*

📝 *Content Creation:*
`/article <topic>` - Deep-dive LinkedIn article
`/thread <topic>` - Twitter/X thread
`/newsletter <topic>` - Newsletter draft
`/digest` - Daily Islamic finance news summary

🏦 *Wealth Tools:*
`/screen <ticker>` - Shariah screening framework
`/zakat <amount>` - Zakat calculation

💻 *Developer Tools:*
`/code <description>` - Generate code
`/debug <error>` - Fix errors
`/sql <question>` - SQL queries
`/regex <pattern>` - Regular expressions
`/image_prompt <concept>` - AI image prompts

Type `/help` for detailed examples.

_Disclaimer: I provide educational information, not fatwas or investment advice. For religious rulings, consult a qualified scholar._
"""
    await update.message.reply_text(welcome, parse_mode='Markdown')

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = """
*How to Use WeiseWealth Assistant:*

💬 *Conversational Mode (Default):*
Just type your question naturally! Examples:
- "What is the difference between murabaha and ijara?"
- "Explain AAOIFI's 33% debt screening rule"
- "How do green sukuk work?"
- "What are the main ESG factors in Islamic finance?"

I'll respond conversationally and remember our chat context.

📝 *Content Commands:*
`/article The impact of AI on wealth management`
`/thread Green sukuk trends in 2026`
`/newsletter Ethical investing for beginners`

🏦 *Wealth Commands:*
`/screen AAPL` - Explains AAOIFI screening framework
`/zakat 50000` - Calculates 2.5% Zakat

💻 *Dev Commands:*
`/code A landing page for a halal investment platform`
`/debug AttributeError: 'Updater' object has no attribute`
`/sql Find top 10 clients by AUM`
`/regex Validate a Saudi national ID`
`/image_prompt Minimalist golden compass on dark marble desk`

*Remember:* I'm here to help, but I'm not a substitute for qualified scholars or professional advisors. When in doubt, I'll say "Allahu A'lam."
"""
    await update.message.reply_text(help_text, parse_mode='Markdown')

# --- WEALTH & CONTENT COMMANDS (same as before) ---

async def article_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a topic!\nExample: `/article The impact of Red Sea shipping disruptions`", parse_mode='Markdown')
        return
    topic = ' '.join(context.args)
    await update.message.reply_text(f"📝 Generating deep-dive article on: *{topic}*...\n(This may take 30-60 seconds)", parse_mode='Markdown')
    
    prompt = f"""You are a senior economic analyst. Today is {datetime.now().strftime('%B %d, %Y')}.
Write a 900-1000 word LinkedIn article on: {topic}.
Frame it with a film whose central dilemma matches the topic. Use bold headings: **Why**, **How**, **To what extent**, **The Sectors Capturing the Shift**, and **Shariah Screening Note**.
Rules: Ground figures in named sources, do not recommend specific stocks, note that Shariah compliance is judged company-by-company by scholars, close with one question for readers. Output ONLY the article."""
    
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.7)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def thread_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a topic!\nExample: `/thread Green sukuk trends`", parse_mode='Markdown')
        return
    topic = ' '.join(context.args)
    await update.message.reply_text(f"🧵 Generating Twitter/X thread on: *{topic}*...", parse_mode='Markdown')
    
    prompt = f"Write a 5 to 7 tweet X (Twitter) thread on: {topic}. Make it highly engaging, with a strong hook in tweet 1, numbered points, and a clear call-to-action in the final tweet. Use relevant emojis sparingly."
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.7)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def newsletter_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a topic!\nExample: `/newsletter Ethical investing`", parse_mode='Markdown')
        return
    topic = ' '.join(context.args)
    await update.message.reply_text(f"📧 Generating newsletter draft on: *{topic}*...", parse_mode='Markdown')
    
    prompt = f"Write a Substack/Beehiiv ready newsletter draft on: {topic}. Include: 1. A catchy subject line. 2. A warm, personal intro. 3. The core analysis (2-3 paragraphs). 4. A 'Question of the Week' for subscribers."
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.7)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def digest_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔍 Scanning latest Islamic Finance & ESG news...")
    try:
        with DDGS() as ddgs:
            results = list(ddgs.news("Islamic finance ESG sustainable investing news", max_results=5))
        if not results:
            await update.message.reply_text("No recent news found.")
            return
        
        news_text = "\n".join([f"- {r['title']} ({r['date']}): {r['body'][:150]}..." for r in results])
        prompt = f"Summarize the following news into the top 3 most important bullet points for an ethical wealth manager. Include the source/date.\n\n{news_text}"
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.5)
        await send_long_message(update, f"📰 *Daily Digest*\n\n{response.choices[0].message.content}")
    except Exception as e:
        await update.message.reply_text(f"❌ Error fetching news: {str(e)}")

async def screen_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide a ticker symbol!\nExample: `/screen AAPL`", parse_mode='Markdown')
        return
    ticker = context.args[0].upper()
    await update.message.reply_text(f"🔎 Analyzing Shariah screening principles for: *{ticker}*...", parse_mode='Markdown')
    
    prompt = f"""Provide a general AAOIFI Shariah screening analysis framework for a company like {ticker}. 
Do NOT fetch live real-time financial data. Instead, explain the 3 key tests an investor must run:
1. Business Activity Screen (Haram revenue < 5%)
2. Financial Ratio Screen (Interest-bearing debt / Market Cap < 33%, etc.)
3. Liquidity Screen (Cash + Interest-bearing securities / Market Cap < 33%)
Conclude with a strong disclaimer that this is educational, and actual compliance must be verified company-by-company by a qualified Shariah scholar using real-time data."""
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.5)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def zakat_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please provide an amount (in USD or your local currency)!\nExample: `/zakat 50000`", parse_mode='Markdown')
        return
    try:
        amount = float(context.args[0])
        zakat_amount = amount * 0.025
        response_text = f"💰 *Zakat Calculation*\n\n"
        response_text += f"Total Amount: {amount:,.2f}\n"
        response_text += f"**Zakat Due (2.5%): {zakat_amount:,.2f}**\n\n"
        response_text += "*Key Rules to Remember:*\n"
        response_text += "1. **Nisab Threshold**: You must hold wealth above the Nisab value (equivalent to 85g of gold or 595g of silver) for one full lunar year (Hawl).\n"
        response_text += "2. **Zakatable Assets**: Cash, stocks (at market value), business inventory, and receivables.\n"
        response_text += "3. **Non-Zakatable Assets**: Primary residence, personal vehicles, and furniture.\n\n"
        response_text += "_Disclaimer: This is a general estimate. Please consult a qualified Islamic scholar or Zakat calculator for your specific circumstances._"
        await update.message.reply_text(response_text, parse_mode='Markdown')
    except ValueError:
        await update.message.reply_text("Invalid amount. Please use numbers only (e.g., `/zakat 50000`).")

# --- DEVELOPER TOOLS (same as before) ---

async def code_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please describe what you need!\nExample: `/code A landing page for a fintech startup`", parse_mode='Markdown')
        return
    req = ' '.join(context.args)
    await update.message.reply_text(f"💻 Generating code for: *{req}*...", parse_mode='Markdown')
    prompt = f"You are a senior full-stack developer. Provide complete, production-ready code for: {req}. Include tech stack, project structure, complete code files, and setup/deployment instructions. Use markdown code blocks."
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.7)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def debug_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please paste the error or buggy code!\nExample: `/debug AttributeError: 'Updater' object has no attribute`", parse_mode='Markdown')
        return
    error_text = ' '.join(context.args)
    await update.message.reply_text("🔧 Analyzing error...", parse_mode='Markdown')
    prompt = f"Act as a senior software engineer. Explain this error clearly and provide the corrected code: {error_text}"
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.5)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def sql_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please describe the data you need!\nExample: `/sql Find top 10 clients by AUM`", parse_mode='Markdown')
        return
    req = ' '.join(context.args)
    await update.message.reply_text("🗄️ Generating SQL query...", parse_mode='Markdown')
    prompt = f"Write an optimized, production-ready SQL query (PostgreSQL) for this request: {req}. Include comments explaining the logic."
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.5)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def regex_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please describe the pattern!\nExample: `/regex Validate a 12-digit Saudi national ID`", parse_mode='Markdown')
        return
    req = ' '.join(context.args)
    await update.message.reply_text("🧩 Generating Regular Expression...", parse_mode='Markdown')
    prompt = f"Write a Regular Expression (Regex) for: {req}. Provide the regex pattern, a brief explanation of how it works, and 2 test cases (one passing, one failing)."
    try:
        response = client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": prompt}], temperature=0.5)
        await send_long_message(update, response.choices[0].message.content)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def image_prompt_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Please describe the image!\nExample: `/image_prompt Minimalist golden compass on dark marble desk`", parse_mode='Markdown')
        return
    req = ' '.join(context.args)
    await update.message.reply_text("🎨 Generating AI image prompt...", parse_mode='Markdown')
    prompt = f"Write a highly detailed, professional prompt for Midjourney or DALL-E to generate an image for this concept: {req}. Include style, lighting, composition, and aspect ratio (e.g., --ar 16:9)."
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
    
    # Register command handlers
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
    
    # Register conversational message handler (catches all non-command text)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    logger.info("Bot is starting with conversational mode + all commands loaded...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
