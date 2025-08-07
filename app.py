from flask import Flask, render_template, jsonify, request, redirect, url_for, flash
import os
from fix_message_parser import parse_fix_message, translate_tags
from flask_socketio import SocketIO, emit, join_room, leave_room
import threading
import time
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import csv
from io import StringIO
import yfinance as yf
try:
    from flask_mail import Mail, Message
except ImportError:
    Mail = None
    Message = None

from itsdangerous import URLSafeTimedSerializer
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
import redis
from loguru import logger
import json
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'supersecretkey')

@app.route("/health")
def health():
    return "OK", 200

REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
socketio = SocketIO(
    app,
    message_queue=REDIS_URL,
    cors_allowed_origins="*",
    async_mode='eventlet',
    logger=True,
    engineio_logger=True,
    ping_interval=25,
    ping_timeout=5
)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' 

LOG_FILE = os.path.join('logs', 'fix_messages.log')
logger.add(LOG_FILE, rotation="1 day", retention="30 days", level="INFO")

try:
    redis_client = redis.from_url(REDIS_URL)
    redis_client.ping()
    logger.info("Redis connection established")
except Exception as e:
    logger.warning(f"Redis connection failed: {e}")
    redis_client = None

app.config['MAIL_SERVER'] = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
app.config['MAIL_PORT'] = int(os.environ.get('MAIL_PORT', 587))
app.config['MAIL_USE_TLS'] = os.environ.get('MAIL_USE_TLS', 'True').lower() == 'true'
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME', 'ritwik.mukherjee68@gmail.com')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD', 'twgr ujmw ffuj ghxf')
app.config['MAIL_DEFAULT_SENDER'] = app.config['MAIL_USERNAME']
mail = Mail(app) if Mail is not None else None
serializer = URLSafeTimedSerializer(app.secret_key or '')

app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('SQLALCHEMY_DATABASE_URI', 'sqlite:///fixdb.sqlite3')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
migrate = Migrate(app, db)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(128), nullable=False)
    confirmed = db.Column(db.Boolean, default=False)

class FixMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    msg_type = db.Column(db.String(10))
    symbol = db.Column(db.String(20))
    raw_message = db.Column(db.Text)
    parsed_data = db.Column(db.Text)
    source = db.Column(db.String(20))

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def store_message_in_redis(message_data):
    if redis_client:
        try:
            message_id = f"fix_msg:{datetime.utcnow().timestamp()}"
            redis_client.setex(
                message_id, 
                7 * 24 * 3600,
                json.dumps(message_data)
            )

            redis_client.lpush('recent_messages', message_id)
            redis_client.ltrim('recent_messages', 0, 999)

            with app.app_context():
                fix_msg = FixMessage(
                    msg_type=message_data.get('MsgType'),
                    symbol=message_data.get('Symbol'),
                    raw_message=message_data.get('raw_message', ''),
                    parsed_data=json.dumps(message_data),
                    source=message_data.get('source', 'unknown')
                )
                db.session.add(fix_msg)
                db.session.commit()

        except Exception as e:
            logger.error(f"Error storing message in Redis: {e}")

def broadcast_message(message_data):
    try:
        store_message_in_redis(message_data)

        socketio.emit('new_message', message_data)

        update_analytics(message_data)

    except Exception as e:
        logger.error(f"Error broadcasting message: {e}")

def update_analytics(message_data):
    if not redis_client:
        return

    try:
        msg_type = message_data.get('MsgType')
        symbol = message_data.get('Symbol')

        if msg_type:
            redis_client.hincrby('analytics:msg_types', msg_type, 1)

        if symbol:
            redis_client.hincrby('analytics:symbols', symbol, 1)

        hour = datetime.utcnow().hour
        redis_client.hincrby('analytics:hourly', str(hour), 1)

        redis_client.incr('analytics:total_messages')

    except Exception as e:
        logger.error(f"Error updating analytics: {e}")

def tail_log():
    last_log_size = 0

    while True:
        try:
            if os.path.exists(LOG_FILE):
                with open(LOG_FILE, 'r', encoding='utf-8') as f:
                    f.seek(last_log_size)
                    lines = f.readlines()

                    if lines:
                        for line in lines:
                            if 'Sending:' in line or 'Received:' in line:
                                try:
                                    raw = line.split('Sending:')[-1] if 'Sending:' in line else line.split('Received:')[-1]
                                    raw = raw.strip().replace('|', '\x01')

                                    parsed = parse_fix_message(raw)
                                    human = translate_tags(parsed)

                                    human['source'] = 'sending' if 'Sending:' in line else 'received'
                                    human['raw_message'] = raw
                                    human['timestamp'] = datetime.utcnow().isoformat()

                                    broadcast_message(human)

                                except Exception as e:
                                    logger.error(f"Error processing log line: {e}")

                    last_log_size = f.tell()

        except Exception as e:
            logger.error(f"Error in log tailing: {e}")

        time.sleep(1)

@socketio.on('connect')
def handle_connect():
    logger.info(f"Client connected: {request.sid}")

    if redis_client:
        try:
            recent_ids = redis_client.lrange('recent_messages', 0, 99)
            for msg_id in recent_ids:
                msg_data = redis_client.get(msg_id)
                if msg_data:
                    emit('new_message', json.loads(msg_data))
        except Exception as e:
            logger.error(f"Error sending recent messages: {e}")

@socketio.on('disconnect')
def handle_disconnect():
    logger.info(f"Client disconnected: {request.sid}")

@socketio.on('join_room')
def handle_join_room(data):
    room = data.get('room')
    if room:
        join_room(room)
        emit('status', {'msg': f'Joined room: {room}'}, room=room)

@socketio.on('leave_room')
def handle_leave_room(data):
    room = data.get('room')
    if room:
        leave_room(room)
        emit('status', {'msg': f'Left room: {room}'}, room=room)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'danger')
            return render_template('register.html')
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'danger')
            return render_template('register.html')
        user = User(username=username, email=email, password=password, confirmed=False)
        db.session.add(user)
        db.session.commit()
        token = serializer.dumps(email, salt='email-confirm')
        confirm_url = url_for('confirm_email', token=token, _external=True)
        try:
            if mail is not None:
                msg = Message('Confirm your FIX Dashboard account', recipients=[email])
                msg.body = f'Hi {username},\n\nPlease confirm your account by clicking the link: {confirm_url}\n\nIf you did not register, ignore this email.'
                mail.send(msg)
                flash('A confirmation email has been sent. Please check your inbox.', 'info')
            else:
                flash('Email service is not configured. Please contact the administrator.', 'danger')
        except Exception as e:
            flash(f'Failed to send confirmation email: {str(e)}', 'danger')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/confirm/<token>')
def confirm_email(token):
    try:
        email = serializer.loads(token, salt='email-confirm', max_age=3600)
    except Exception:
        flash('The confirmation link is invalid or has expired.', 'danger')
        return redirect(url_for('login'))
    user = User.query.filter_by(email=email).first()
    if user:
        user.confirmed = True
        db.session.commit()
        flash('Your account has been confirmed. You can now log in.', 'success')
        return redirect(url_for('login'))
    flash('Account not found.', 'danger')
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and password == user.password:
            if not user.confirmed:
                flash('Please confirm your email before logging in.', 'warning')
                return render_template('login.html')
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/api/analytics')
@login_required
def api_analytics():
    if not redis_client:
        return jsonify({'error': 'Redis not available'}), 503

    try:
        msg_types = redis_client.hgetall('analytics:msg_types')
        symbols = redis_client.hgetall('analytics:symbols')
        hourly = redis_client.hgetall('analytics:hourly')
        total_messages = redis_client.get('analytics:total_messages') or 0

        analytics = {
            'total_messages': int(total_messages),
            'msg_types': {k.decode(): int(v) for k, v in msg_types.items()},
            'symbols': {k.decode(): int(v) for k, v in symbols.items()},
            'hourly': {int(k.decode()): int(v) for k, v in hourly.items()}
        }

        return jsonify(analytics)

    except Exception as e:
        logger.error(f"Error getting analytics: {e}")
        return jsonify({'error': 'Failed to get analytics'}), 500

@app.route('/api/messages/recent')
@login_required
def api_recent_messages():
    if not redis_client:
        return jsonify({'error': 'Redis not available'}), 503

    try:
        limit = min(int(request.args.get('limit', 100)), 1000)
        recent_ids = redis_client.lrange('recent_messages', 0, limit - 1)

        messages = []
        for msg_id in recent_ids:
            msg_data = redis_client.get(msg_id)
            if msg_data:
                messages.append(json.loads(msg_data))

        return jsonify({'messages': messages})

    except Exception as e:
        logger.error(f"Error getting recent messages: {e}")
        return jsonify({'error': 'Failed to get messages'}), 500

@app.route('/api/health')
def health_check():
    try:
        redis_status = 'healthy' if redis_client and redis_client.ping() else 'unhealthy'

        db_status = 'healthy'
        try:
            db.session.execute('SELECT 1')
        except:
            db_status = 'unhealthy'

        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.utcnow().isoformat(),
            'services': {
                'redis': redis_status,
                'database': db_status
            }
        })

    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }), 500

@app.route('/')
@login_required
def dashboard():
    messages = []

    if redis_client:
        try:
            recent_ids = redis_client.lrange('recent_messages', 0, 99)
            for msg_id in recent_ids:
                msg_data = redis_client.get(msg_id)
                if msg_data:
                    messages.append(json.loads(msg_data))
        except Exception as e:
            logger.error(f"Error getting messages from Redis: {e}")

    if not messages and os.path.exists(LOG_FILE):
        with open(LOG_FILE, 'r', encoding='utf-8') as f:
            lines = f.readlines()[-100:]
            for line in lines:
                if 'Sending:' in line or 'Received:' in line:
                    raw = line.split('Sending:')[-1] if 'Sending:' in line else line.split('Received:')[-1]
                    raw = raw.strip().replace('|', '\x01')
                    parsed = parse_fix_message(raw)
                    human = translate_tags(parsed)
                    messages.append(human)

    insights = get_analytics_insights()

    return render_template('dashboard.html', messages=messages[::-1], insights=insights, user=current_user)

def get_analytics_insights():
    if redis_client:
        try:
            msg_types = redis_client.hgetall('analytics:msg_types')
            symbols = redis_client.hgetall('analytics:symbols')
            total_messages = int(redis_client.get('analytics:total_messages') or 0)

            msg_type_counts = {k.decode(): int(v) for k, v in msg_types.items()}
            symbol_counts = {k.decode(): int(v) for k, v in symbols.items()}

            insights = {
                'total': total_messages,
                'new': msg_type_counts.get('D', 0),
                'canceled': msg_type_counts.get('F', 0),
                'replaced': msg_type_counts.get('G', 0),
                'execution_reports': msg_type_counts.get('8', 0),
                'avg_order_size': 0,
                'fill_rate': 0,
                'top_symbols': sorted(symbol_counts.items(), key=lambda x: x[1], reverse=True)[:5],
                'volume_labels': [],
                'volume_data': [],
                'status_labels': [],
                'status_data': [],
                'symbol_labels': list(symbol_counts.keys())[:5],
                'symbol_data': list(symbol_counts.values())[:5],
            }

            return insights

        except Exception as e:
            logger.error(f"Error getting Redis analytics: {e}")

    from collections import Counter, defaultdict
    order_sizes = []
    status_counts = Counter()
    symbol_counts = Counter()
    volume_by_minute = defaultdict(int)
    filled = 0
    total_orders = 0

    messages = FixMessage.query.order_by(FixMessage.timestamp.desc()).limit(1000).all()

    for msg in messages:
        try:
            msg_data = json.loads(msg.parsed_data)

            if msg_data.get('MsgType') == 'D':
                total_orders += 1
                symbol = msg_data.get('Symbol')
                if symbol:
                    symbol_counts[symbol] += 1
                qty = msg_data.get('OrderQty')
                try:
                    order_sizes.append(float(qty))
                except (TypeError, ValueError):
                    pass
                if msg_data.get('SendingTime'):
                    min_key = msg_data['SendingTime'][:13]
                    volume_by_minute[min_key] += 1

            if msg_data.get('OrdStatus'):
                status_counts[msg_data['OrdStatus']] += 1
            if msg_data.get('OrdStatus') == '2':
                filled += 1

        except Exception as e:
            logger.error(f"Error processing message: {e}")

    avg_order_size = sum(order_sizes) / len(order_sizes) if order_sizes else 0
    fill_rate = (filled / total_orders * 100) if total_orders else 0
    top_symbols = symbol_counts.most_common(5)
    volume_by_minute_sorted = sorted(volume_by_minute.items())
    volume_labels = [k for k, v in volume_by_minute_sorted]
    volume_data = [v for k, v in volume_by_minute_sorted]
    status_labels = list(status_counts.keys())
    status_data = [status_counts[k] for k in status_labels]
    symbol_labels = [s for s, _ in top_symbols]
    symbol_data = [c for _, c in top_symbols]

    return {
        'total': len(messages),
        'new': sum(1 for msg in messages if json.loads(msg.parsed_data).get('MsgType') == 'D'),
        'canceled': sum(1 for msg in messages if json.loads(msg.parsed_data).get('MsgType') == 'F'),
        'replaced': sum(1 for msg in messages if json.loads(msg.parsed_data).get('MsgType') == 'G'),
        'execution_reports': sum(1 for msg in messages if json.loads(msg.parsed_data).get('MsgType') == '8'),
        'avg_order_size': round(avg_order_size, 2),
        'fill_rate': round(fill_rate, 2),
        'top_symbols': top_symbols,
        'volume_labels': volume_labels,
        'volume_data': volume_data,
        'status_labels': status_labels,
        'status_data': status_data,
        'symbol_labels': symbol_labels,
        'symbol_data': symbol_data,
    }

@app.route('/api/messages')
@login_required
def api_messages():
    messages = []
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, 'r', encoding='utf-8') as f:
            lines = f.readlines()[-100:]
            for line in lines:
                if 'Sending:' in line or 'Received:' in line:
                    raw = line.split('Sending:')[-1] if 'Sending:' in line else line.split('Received:')[-1]
                    raw = raw.strip().replace('|', '\x01')
                    parsed = parse_fix_message(raw)
                    human = translate_tags(parsed)
                    messages.append(human)
    return jsonify(messages=messages[::-1])

@app.route('/export')
@login_required
def export_csv():
    msg_type = request.args.get('type', '')
    symbol = request.args.get('symbol', '').upper()
    search = request.args.get('search', '').lower()
    messages = []
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, 'r', encoding='utf-8') as f:
            lines = f.readlines()[-100:]
            for line in lines:
                if 'Sending:' in line or 'Received:' in line:
                    raw = line.split('Sending:')[-1] if 'Sending:' in line else line.split('Received:')[-1]
                    raw = raw.strip().replace('|', '\x01')
                    parsed = parse_fix_message(raw)
                    human = translate_tags(parsed)
                    messages.append(human)
    filtered = []
    for msg in messages:
        match = True
        if msg_type and msg.get('MsgType') != msg_type:
            match = False
        if symbol and (not msg.get('Symbol') or msg.get('Symbol').upper() != symbol):
            match = False
        if search and not any(search in str(v).lower() for v in msg.values()):
            match = False
        if match:
            filtered.append(msg)
    if not filtered:
        return 'No data to export', 400
    output = StringIO()
    all_fieldnames = set()
    for msg in filtered:
        all_fieldnames.update(msg.keys())
    fieldnames = list(all_fieldnames)
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(filtered)
    output.seek(0)
    return app.response_class(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment;filename=fix_messages.csv'}
    )

@app.route('/api/price')
@login_required
def api_price():
    symbol = request.args.get('symbol', '').upper()
    if not symbol:
        return {'error': 'No symbol provided'}, 400

    try:
        ticker = yf.Ticker(symbol)

        try:
            hist = ticker.history(period='1d')
            if not hist.empty:
                price = hist['Close'].iloc[-1]
                return {'symbol': symbol, 'price': float(price)}
        except Exception:
            pass

        try:
            info = ticker.info
            price = None

            price_fields = ['regularMarketPrice', 'currentPrice', 'previousClose', 'open']
            for field in price_fields:
                if field in info and info[field] is not None:
                    price = info[field]
                    break

            if price is not None:
                return {'symbol': symbol, 'price': float(price)}
        except Exception:
            pass

        mock_prices = {
            'AAPL': 150.0, 'GOOG': 2800.0, 'TSLA': 250.0, 
            'MSFT': 300.0, 'AMZN': 130.0, 'META': 350.0,
            'NVDA': 450.0, 'NFLX': 500.0, 'SPY': 400.0
        }

        if symbol in mock_prices:
            return {'symbol': symbol, 'price': mock_prices[symbol], 'note': 'Mock price (API unavailable)'}

        return {'error': 'Price not found for symbol'}, 404

    except Exception as e:
        return {'error': f'Error fetching price: {str(e)}'}, 500

if __name__ == '__main__':
    import sys
    if '--populate-sample' in sys.argv:

        import random
        from datetime import datetime, timedelta
        SOH = '|'
        log_path = os.path.join('logs', 'fix_messages.log')
        symbols = ['AAPL', 'GOOG', 'TSLA', 'MSFT', 'AMZN']
        msg_types = ['D', 'F', 'G', '8']
        ord_status_map = {'D': '0', 'F': '4', 'G': '5', '8': '2'}
        now = datetime.now()
        lines = []
        for i in range(30):
            msg_type = random.choice(msg_types)
            symbol = random.choice(symbols)
            qty = random.randint(10, 500)
            price = round(random.uniform(100, 3000), 2)
            dt = now - timedelta(minutes=random.randint(0, 1440))
            sending_time = dt.strftime('%Y%m%d-%H:%M:%S')
            cl_ord_id = str(random.randint(10000, 99999))

            fix_fields = [
                f'8=FIX.4.2',
                f'9=100',
                f'35={msg_type}',
                f'49=CLIENT12',
                f'56=BROKER12',
                f'34={i+1}',
                f'52={sending_time}',
                f'11={cl_ord_id}',
                f'55={symbol}',
                f'38={qty}',
                f'44={price}',
                f'39={ord_status_map[msg_type]}',
                f'10=000',
            ]
            fix_msg = SOH.join(fix_fields) + SOH
            lines.append(f"{dt.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]} | INFO     | __main__:run_client:213 - Sending: {fix_msg}")
            lines.append(f"{dt.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]} | INFO     | __main__:handle_client:40 - Received: {fix_msg}")
        with open(log_path, 'a', encoding='utf-8') as f:
            for line in lines:
                f.write(line + '\n')
        print(f"Sample data written to {log_path}")
        sys.exit(0)

    t = threading.Thread(target=tail_log, daemon=True)
    t.start()
    socketio.run(app, debug=True) 