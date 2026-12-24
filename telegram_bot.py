import os
import logging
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

# ==================== CONTENT GENERATION ====================
def generate_linkedin_article(topic):
    """Generate a LinkedIn article using the WeiseCompass editorial workflow."""
    prompt = f"""
You are a senior economic analyst. Today's date is {__import__('datetime').datetime.now().strftime('%B %d, %Y')}.

Write a LinkedIn article of about 900 to 1,000 words on: {topic}

Voice: Measured, analytical, and informative. Commentary, not investment advice.

Frame the article with a film whose central dilemma matches the topic. Open and close with a brief reference to it. Use one or two further references in the body. Do not retell the plot.

Organize around three bold headings:

**Why:** What is the exposure, and why does it matter now?
**How:** What responses exist, and what are their concrete capacities and limits?
**To what extent:** How far do these responses reduce the risk, and what are the timelines, costs, and open uncertainties?

**The Sectors Capturing the Shift:**
Identify three asset-backed sectors that will structurally benefit. For each:
- Name the sector
- Explain in 2-3 sentences how it benefits
- Name 2-3 representative companies as examples
- Note risks and limitations

**Shariah Screening Note:**
For each sector, add a brief note on:
- Whether the sector is generally permissible in principle
- Common screening issues (AAOIFI 33% debt threshold, market-cap denominator trap)
- Reminder that permissibility is judged company-by-company by qualified scholars

Rules:
- Ground every figure in a named source with date
- Do not present any sector as a guaranteed investment
- Close with one question for readers

Output ONLY the article, ready to post.
"""
    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7
    )
    return response.choices[0].message.content

# ==================== WEBSITE CODING ====================
def generate_website_code(requirement):
    """Generate website code based on user requirements."""
    prompt = f"""
You are a senior full-stack web developer. The user needs a website with the following requirements:

{requirement}

Provide a complete, production-ready solution:

1. **Tech Stack Recommendation** (one line)
2. **Project Structure** (folder layout)
3. **Complete Code** for all necessary files (HTML, CSS, JS, or React/Next.js components)
4. **Setup Instructions** (how to run it locally)
5. **Deployment Guide** (Vercel/Netlify/GitHub Pages)

Rules:
- Use modern, clean code with comments
- Make it responsive and accessible
- If it's a static site, use vanilla HTML/CSS/JS
- If it needs a backend, recommend the simplest stack (e.g., Next.js, Flask)
- Include package.json or requirements.txt if needed
- Keep code concise but complete

Format the response with clear markdown headers and code blocks.
"""
    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7
    )
    return response.choices[0].message.content

# ==================== TELEGRAM HANDLERS ====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a message when the command /start is issued."""
    welcome = """
🚀 *Welcome to WeiseWealth Assistant*

I can help you with:

📝 *Content Creation*
`/article <topic>` - Generate a LinkedIn article on any topic

💻 *Website Coding*
`/code <description>` - Generate website code based on your requirements

*Examples:*
`/article The impact of Red Sea shipping disruptions on global supply chains`
`/code A landing page for a Shariah-compliant wealth management startup with a hero section, services, and contact form`

Just type a command and I'll get to work!
"""
    await update.message.reply_text(welcome, parse_mode='Markdown')

async def article_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /article command."""
    if not context.args:
        await update.message.reply_text("Please provide a topic!\n\nExample: `/article The impact of Red Sea shipping disruptions`", parse_mode='Markdown')
        return
    
    topic = ' '.join(context.args)
    await update.message.reply_text(f"📝 Generating article on: *{topic}*\n\nThis may take 30-60 seconds...", parse_mode='Markdown')
    
    try:
        article = generate_linkedin_article(topic)
        # Telegram has a 4096 character limit per message, so split if needed
        if len(article) > 4000:
            for i in range(0, len(article), 4000):
                await update.message.reply_text(article[i:i+4000])
        else:
            await update.message.reply_text(article)
    except Exception as e:
        logger.error(f"Error generating article: {e}")
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def code_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /code command."""
    if not context.args:
        await update.message.reply_text("Please describe what you need!\n\nExample: `/code A landing page for a fintech startup`", parse_mode='Markdown')
        return
    
    requirement = ' '.join(context.args)
    await update.message.reply_text(f"💻 Generating code for: *{requirement}*\n\nThis may take 30-60 seconds...", parse_mode='Markdown')
    
    try:
        code = generate_website_code(requirement)
        # Split long responses
        if len(code) > 4000:
            for i in range(0, len(code), 4000):
                await update.message.reply_text(code[i:i+4000])
        else:
            await update.message.reply_text(code)
    except Exception as e:
        logger.error(f"Error generating code: {e}")
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a message when the command /help is issued."""
    help_text = """
*Available Commands:*

`/start` - Show welcome message
`/article <topic>` - Generate a LinkedIn article
`/code <description>` - Generate website code
`/help` - Show this help message

*Tips:*
- Be specific with your topics for better results
- For articles, include current events or trends
- For code, describe the purpose, features, and style you want
"""
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log errors caused by updates."""
    logger.warning(f'Update {update} caused error {context.error}')

def main():
    """Start the bot."""
    TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
    if not TELEGRAM_TOKEN:
        raise ValueError("TELEGRAM_TOKEN not set!")
    
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    
    # Register handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("article", article_command))
    application.add_handler(CommandHandler("code", code_command))
    application.add_handler(CommandHandler("help", help_command))
    
    # Error handler
    application.add_error_handler(error_handler)
    
    # Start the bot
    logger.info("Bot is starting...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
