import os
import re
import time
import pprint
import random
import datetime
from textblob import TextBlob
from flask_cors import CORS
from flask import Flask, render_template, request, jsonify, make_response

# from demo import generate_forecast_response
from module.weather import get_weather, get_forecast, generate_current_weather_response
from module.news_feed import news_api
# from module.question_ans import answer_gk_question, get_detailed_answer
# from module.emotion_intent_menegar import analyze_command
# from module.emotion_intent_manager import emotion_intent_manage
from module.scan.wifi_scenar import WiFiScanner
from module.scan.wifi.wifi_Packet_Sniffing import get_wifi_sniffer
# from module.task_menegrar import intent_type

from jarvish_orchestrator import JarvishOrchestrator

jarvish_core = JarvishOrchestrator()

app = Flask(__name__)
CORS(app)

default_location = 'kolkata'

def normalize_input(text: str) -> str:
    """Normalize text by converting to lowercase and stripping whitespace"""
    pass

def fix_sentence(sentence: str) -> str:
    """Fix spelling mistakes in a given sentence"""
    blob = TextBlob(sentence)
    return str(blob.correct())


def command_identifier(command):
    """
    Identifies the type of command/question the user is asking.
    Returns a dictionary with command_type and confidence score.
    """
    if not command:
        return {'command_type': 'unknown', 'confidence': 0, 'keywords': []}
    
    command = command.lower().strip()
    
    # Define command categories and their keywords
    command_categories = {
        'weather': {
            'keywords': ['weather', 'temperature', 'forecast', 'rain', 'sunny', 'cloudy', 'humid', 
                        'humidity', 'pressure', 'wind', 'storm', 'snow', 'hot', 'cold', 'warm',
                        'climate', 'today', 'tomorrow', 'current', 'prediction', 'atmospheric'],
            'patterns': [r'weather\s+(?:in|of|for|at)', r'temperature\s+(?:in|of|for|at)',
                        r'how.*(?:hot|cold|warm)', r'what.*weather', r'is\s+it\s+(?:raining|sunny|cloudy)']
        },
        'open': {
            'keywords': ['open', 'launch', 'start', 'run', 'execute', 'access', 'show', 'display'],
            'patterns': [r'open\s+\w+', r'launch\s+\w+', r'start\s+\w+', r'run\s+\w+',
                        r'can\s+you\s+open', r'please\s+open']
        },
        'news': {
            'keywords': ['news', 'headlines', 'breaking', 'latest', 'current events', 'updates',
                        'article', 'report', 'journalism', 'media', 'press', 'story', 'trending'],
            'patterns': [r'latest\s+news', r'breaking\s+news', r'news\s+(?:about|on|for)',
                        r'what.*happening', r'current\s+events', r'headlines']
        },
        'clock': {
            'keywords': ['time', 'clock', 'alarm', 'timer', 'schedule', 'reminder', 'wake', 'alert',
                        'set', 'hour', 'minute', 'second', 'am', 'pm', 'morning', 'evening'],
            'patterns': [r'set\s+(?:alarm|timer)', r'what\s+time', r'current\s+time',
                        r'wake\s+me\s+up', r'remind\s+me', r'timer\s+for']
        },
        'question': {
            'keywords': ['what', 'how', 'when', 'where', 'why', 'who', 'which', 'can', 'could',
                        'would', 'should', 'is', 'are', 'do', 'does', 'will', 'help', 'tell'],
            'patterns': [r'^(?:what|how|when|where|why|who|which)', r'can\s+you', r'could\s+you',
                        r'would\s+you', r'help\s+me', r'tell\s+me']
        },
        'greeting': {
            'keywords': ['hello', 'hi', 'hey', 'good morning', 'good evening', 'good afternoon',
                        'greetings', 'howdy', 'wassup', 'sup'],
            'patterns': [r'^(?:hello|hi|hey)', r'good\s+(?:morning|evening|afternoon)']
        }
    }
    
    # Calculate scores for each category
    category_scores = {}
    matched_keywords = []
    
    for category, data in command_categories.items():
        score = 0
        category_keywords = []
        
        # Check keyword matches
        for keyword in data['keywords']:
            if keyword in command:
                score += 1
                category_keywords.append(keyword)
                matched_keywords.append(keyword)
        
        # Check pattern matches (higher weight)
        for pattern in data['patterns']:
            if re.search(pattern, command):
                score += 2  # Patterns get higher weight
        
        # Normalize score by number of possible keywords
        if len(data['keywords']) > 0:
            category_scores[category] = {
                'score': score,
                'normalized': score / len(data['keywords']) * 100,
                'keywords': category_keywords
            }
    
    # Find the category with highest score
    if not category_scores:
        return {'command_type': 'unknown', 'confidence': 0, 'keywords': []}
    
    best_category = max(category_scores.items(), key=lambda x: x[1]['score'])
    category_name = best_category[0]
    category_data = best_category[1]
    
    # Calculate confidence based on score and context
    confidence = min(category_data['normalized'], 100)
    
    # Special case: if it's a question but also contains specific keywords, prioritize the specific category
    if category_name == 'question' and len(category_scores) > 1:
        other_categories = {k: v for k, v in category_scores.items() if k != 'question'}
        if other_categories:
            best_specific = max(other_categories.items(), key=lambda x: x[1]['score'])
            if best_specific[1]['score'] > 0:
                category_name = best_specific[0]
                category_data = best_specific[1]
                confidence = min(category_data['normalized'] + 20, 100)  # Boost confidence for specific matches
    
    # Handle low confidence cases
    if confidence < 10:
        category_name = 'unknown'
    
    return {
        'command_type': category_name,
        'confidence': round(confidence, 2),
        'keywords': category_data['keywords'] if confidence >= 10 else [],
        'all_matches': matched_keywords,
        'raw_scores': category_scores
    }

def analyze_sentiment_emotion(command: str) -> dict:
    """Analyze sentiment and emotion in the command."""
    # Placeholder for sentiment analysis logic
    return {
        'sentiment': 'positive',
        'emotion': 'joy'
    }

def process_weather_command(command):
    if not command:
        return {'location': default_location, 'weather_type': 'current', 'data': 'Invalid command'}
    
    command = command.lower().strip()
    
    # Weather keywords and their types
    weather_keywords = {
        'forecast': ['forecast', 'prediction', 'future', 'tomorrow', 'next', 'upcoming'],
        'current': ['current', 'now', 'today', 'present', 'temperature', 'weather'],
        'humidity': ['humidity', 'humid', 'moisture'],
        'pressure': ['pressure', 'atmospheric'],
        'wind': ['wind', 'breeze', 'gust']
    }

    # Determine weather type FIRST (before location extraction)
    weather_type = 'current'  # default
    weather_keywords_found = []
    
    for w_type, keywords in weather_keywords.items():
        for keyword in keywords:
            if keyword in command:
                weather_type = w_type
                weather_keywords_found.append(keyword)
                break
        if weather_keywords_found:
            break
    

    # Common location patterns (improved to avoid weather keywords)
    location_patterns = [
        r'\bin\s+([a-zA-Z\s]+?)(?:\s|$|,|\?)',
        r'\bof\s+([a-zA-Z\s]+?)(?:\s|$|,|\?)',
        r'\bat\s+([a-zA-Z\s]+?)(?:\s|$|,|\?)',
        r'\bfor\s+([a-zA-Z\s]+?)(?:\s|$|,|\?)',
        r'weather\s+(?:forecast\s+|current\s+|humidity\s+|pressure\s+|wind\s+)?(?:in\s+|of\s+|for\s+|at\s+)?([a-zA-Z\s]+?)(?:\s|$|,|\?)'
    ]

    # Extract location
    extracted_location = None
    for pattern in location_patterns:
        match = re.search(pattern, command)
        if match:
            location = match.group(1).strip()
            # Clean up common words that might be captured (including weather keywords)
            stop_words = ['like', 'today', 'tomorrow', 'now', 'there', 'here', 'is', 'will', 'be', 
                         'forecast', 'current', 'humidity', 'pressure', 'wind', 'weather', 
                         'prediction', 'future', 'next', 'upcoming', 'present', 'humid', 
                         'moisture', 'atmospheric', 'breeze', 'gust']
            
            if location.lower() not in stop_words and len(location) > 2:
                # Additional check: make sure it's not a weather keyword
                is_weather_keyword = any(location.lower() in keywords for keywords in weather_keywords.values())
                if not is_weather_keyword:
                    extracted_location = location.title()
                    break
    
    # Use default location if none found
    location = extracted_location if extracted_location else default_location
    
    # Get weather data based on type
    try:
        if weather_type == 'forecast':
            weather_data = get_forecast(location)
        else:
            print(f"Getting current weather for {location}...")  # Fixed log message
            weather_data = get_weather(location)

        full_data = {
            "location": location,
            "weather_type": weather_type,
            "data": weather_data
        }

        ans = generate_current_weather_response(full_data)

        return ans
    except Exception as e:
        return {
            "location": location,
            "weather_type": weather_type,
            "data": f"Sorry, couldn't get weather data for {location}. Error: {str(e)}"
        }

def fusion_Calculations(emotion_label, intent_label, emotion_confidence, intent_confidence):
    """Combine confidence scores from emotion, intent, and task analyses."""
    e_congf = emotion_confidence/100 if emotion_confidence is not None else 0
    i_conf = intent_confidence/100 if intent_confidence is not None else 0

    w_e = 0.4  # Weight for emotion confidence
    w_i = 0.6  # Weight for intent confidence

    # Fusion Scoring
    fusion_score = (e_congf * w_e + i_conf * w_i) if i_conf <= 40 else e_congf 

    # Case A: Emotion + Intent Detected
    if emotion_confidence < 40 and intent_confidence < 30:
        if fusion_score >= 0.07:
            """"Action → task + emotional tone"""
            proses = "task + emotional"
            # emotion_inten_response = emotion_inten_manage(emotion_label, intent_label, e_congf, i_conf, proses) if emotion_inten_manage else None

        elif (0.4 <= fusion_score <= 0.7):
            """Action → Ask for confirmation before acting"""
            proses = "Ask for confirmation before acting"

        elif (fusion_score > 0.4):
            """Reject → Provide fallback response."""
            proses = "Provide fallback response"

    # Case B: Emotion Only (No Intent)
    elif emotion_confidence >= 40 and intent_confidence < 30:
        if (fusion_score >= 0.70):
            """Action → empathetically + suggest helpful action."""
            intent = 'unknown'
        elif (0.4 <= fusion_score < 0.7):
            """Action → Soft acknowledgment + ask if action is needed."""
            intent = 'unknown'


    return fusion_score


@app.route("/process_command", methods=["POST" , "GET"])
def process_command():
    command = request.json.get("command")
    user_id = request.json.get("user_id", "default_user")  # Get user ID or use default
    start_time = time.time()
    print(f"\nUser ID: {user_id}")
    print(f"\nStart processing at {start_time}")

    print(f"Processing command...{command}")

    command = fix_sentence(command)
    print(f"\nCorrected command: {command}")
    
    # Check cache for quick responses (weather, news, etc.)
    cached_response = None
    
    try:
        print(command)
        responce = jarvish_core(command)
        print(responce)
    

        return jsonify({
            # "emotion": emotion_label,
            # "emotion_confidence": emotion_confidence,
            # "intent": intent_label,
            # "intent_confidence": intent_confidence,
            # "is_task": task,
            # "task_confidence": task_confidence,
            "response":responce['response']
            # "response": " command prosses susescfull"
        })
    except Exception as e: 
        print(f"Error processing command: {e}")










@app.route("/api/weather", methods=["GET", "POST"])
def weather():
    try:
        city = request.json.get("city", "Kolkata")
        print(city)
        weather_data = get_weather(city)
        # print(weather_data)
        return jsonify({"success": True, "data": weather_data})
    except Exception as e:
        print(f"Error fetching weather data: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/weather/forecast', methods=["GET", "POST"])
def get_weather_forecast():
    try:
        city = request.json.get("city", "Kolkata")
        print(f"City: {city}")
        forecast_data = get_forecast(city)
        # print("Weather forecast:", forecast_data, "\n")
        # print(forecast_data.forecast[1])
        return jsonify({"success": True, "data": forecast_data})
    except Exception as e:
        print(f"Error fetching forecast data: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/weather/current')
def get_current_weather():
    lat = request.args.get('lat', type=float)
    lon = request.args.get('lon', type=float)



@app.route('/api/news' , methods=["GET", "POST"])
def get_news():
    try:
        print("Fetching news...")
        category = request.json.get('category', 'all')
        page = request.json.get('page', 1)
        page_size = request.json.get('page_size', 20)

        news_data = news_api.get_news_by_category(category, page, page_size)
        # print(f"News data fetched: {news_data}")
        return jsonify(news_data)
    except Exception as e:
        print(f"Error fetching news: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/news/search')
def search_news():
    query = request.args.get('q', '')
    limit = request.args.get('limit', 20, type=int)
    
    if not query:
        return jsonify({'success': False, 'error': 'Query parameter required'}), 400
    
    search_results = news_api.search_news(query, limit)
    return jsonify(search_results)

@app.route('/api/news/trending')
def get_trending():
    trending_data = news_api.get_trending_topics()
    return jsonify(trending_data)

@app.route('/api/news/categories')
def get_categories():
    categories = [
        {'id': 'all', 'name': 'All News', 'count': 247, 'icon': '🌐'},
        {'id': 'technology', 'name': 'Technology', 'count': 89, 'icon': '💻'},
        {'id': 'ai', 'name': 'Artificial Intelligence', 'count': 45, 'icon': '🤖'},
        {'id': 'science', 'name': 'Science', 'count': 67, 'icon': '🧬'},
        {'id': 'space', 'name': 'Space', 'count': 23, 'icon': '🚀'},
        {'id': 'cybersecurity', 'name': 'Cybersecurity', 'count': 31, 'icon': '🔒'},
        {'id': 'quantum', 'name': 'Quantum Computing', 'count': 12, 'icon': '⚛️'},
        {'id': 'biotech', 'name': 'Biotechnology', 'count': 19, 'icon': '🧪'}
    ]
    
    return jsonify({'success': True, 'categories': categories})


@app.route('/api/system_status', methods=['GET', 'POST'])
def system_status():
    try:
        import psutil
        cpu_usage = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        uptime_seconds = time.time() - psutil.boot_time()
        uptime_str = str(datetime.timedelta(seconds=int(uptime_seconds)))

        status = {
            'cpu_usage_percent': cpu_usage,
            'memory_total_gb': round(memory.total / (1024 ** 3), 2),
            'memory_used_gb': round(memory.used / (1024 ** 3), 2),
            'memory_free_gb': round(memory.available / (1024 ** 3), 2),
            'memory_usage_percent': memory.percent,
            'disk_total_gb': round(disk.total / (1024 ** 3), 2),
            'disk_used_gb': round(disk.used / (1024 ** 3), 2),
            'disk_free_gb': round(disk.free / (1024 ** 3), 2),
            'disk_usage_percent': disk.percent,
            'system_uptime': uptime_str
        }

        return jsonify({'success': True, 'status': status})
    except Exception as e:
        print(f"Error fetching system status: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500






# ================================
# WIFI SCANNING API ENDPOINTS
# ================================

@app.route('/api/scan/wifi', methods=['GET'])
def scan_wifi_networks():
    """Scan for active WiFi networks"""
    try:
        scanner = WiFiScanner()
        result = scanner.scan_active_wifi_networks(include_details=True)
        
        if result['status'] == 'success':
            return jsonify({
                "success": True,
                "message": result['message'],
                "data": {
                    "networks": result['networks'],
                    "scan_time": result['scan_time'],
                    "os": result.get('os', 'unknown'),
                    "total_networks": len(result['networks'])
                }
            })
        else:
            return jsonify({
                "success": False,
                "message": result['message'],
                "data": {}
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"WiFi scan failed: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/scan/wifi/quick', methods=['GET'])
def quick_wifi_scan():
    """Quick WiFi scan with basic information"""
    try:
        from module.scan.wifi_scenar import quick_wifi_scan
        result = quick_wifi_scan()
        
        if result['status'] == 'success':
            return jsonify({
                "success": True,
                "message": result['message'],
                "data": result['networks']
            })
        else:
            return jsonify({
                "success": False,
                "message": result['message'],
                "data": {}
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Quick WiFi scan failed: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/scan/wifi/nearby', methods=['GET'])
def get_nearby_wifi():
    """Get nearby WiFi networks with good signal"""
    try:
        min_signal = request.args.get('min_signal', 60, type=int)
        from module.scan.wifi_scenar import get_nearby_networks
        
        result = get_nearby_networks(min_signal)
        
        if result['status'] == 'success':
            return jsonify({
                "success": True,
                "message": result['message'],
                "data": result['networks']
            })
        else:
            return jsonify({
                "success": False,
                "message": result['message'],
                "data": {}
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Nearby WiFi scan failed: {str(e)}",
            "data": {}
        }), 500

# ================================
# ADVANCED WIFI PACKET SNIFFING AND DEVICE ANALYSIS API ENDPOINTS
# ================================

@app.route('/api/scan/wifi/passive/start', methods=['POST'])
def start_passive_wifi_monitoring():
    """Start passive WiFi packet monitoring and device discovery"""
    try:
        data = request.get_json() or {}
        interface = data.get('interface')
        duration = data.get('duration', 300)  # Default 5 minutes
        channel_hopping = data.get('channel_hopping', True)
        
        sniffer = get_wifi_sniffer()
        
        # Check if already monitoring
        status = sniffer.get_monitoring_status()
        if status['is_monitoring']:
            return jsonify({
                "success": False,
                "message": "Passive monitoring already active",
                "data": status
            }), 400
        
        # Start monitoring
        result = sniffer.start_monitoring(interface=interface, duration=duration)
        
        if result['status'] == 'started':
            return jsonify({
                "success": True,
                "message": result['message'],
                "data": {
                    "interface": result['interface'],
                    "duration": result['duration'],
                    "channel_hopping": result['channel_hopping'],
                    "monitoring_id": f"passive_{int(time.time())}"
                }
            })
        else:
            return jsonify({
                "success": False,
                "message": result['message'],
                "data": {}
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Failed to start passive monitoring: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/scan/wifi/passive/stop', methods=['POST'])
def stop_passive_wifi_monitoring():
    """Stop passive WiFi monitoring"""
    try:
        sniffer = get_wifi_sniffer()
        result = sniffer.stop_monitoring()
        
        return jsonify({
            "success": True,
            "message": result['message'],
            "data": {
                "duration": result['duration'],
                "packets_captured": result['packets_captured'],
                "devices_discovered": result['devices_discovered'],
                "access_points_found": result['access_points_found']
            }
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Failed to stop passive monitoring: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/scan/wifi/passive/status', methods=['GET'])
def get_passive_monitoring_status():
    """Get current passive monitoring status"""
    try:
        sniffer = get_wifi_sniffer()
        status = sniffer.get_monitoring_status()
        
        return jsonify({
            "success": True,
            "message": "Status retrieved",
            "data": status
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Failed to get status: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/scan/wifi/devices', methods=['GET'])
def get_discovered_wifi_devices():
    """Get all discovered WiFi devices from passive monitoring"""
    try:
        include_details = request.args.get('include_details', 'true').lower() == 'true'
        rssi_threshold = request.args.get('rssi_threshold', type=int)
        device_type = request.args.get('device_type')
        
        sniffer = get_wifi_sniffer()
        result = sniffer.get_discovered_devices(include_details=include_details)
        
        devices = result['devices']
        
        # Apply filters
        if rssi_threshold is not None:
            devices = {
                mac: device for mac, device in devices.items()
                if device.get('current_signal', -100) >= rssi_threshold
            }
        
        if device_type:
            devices = {
                mac: device for mac, device in devices.items()
                if device.get('device_type') == device_type
            }
        
        return jsonify({
            "success": True,
            "message": f"Found {len(devices)} devices",
            "data": {
                "devices": devices,
                "total_count": len(devices),
                "filters_applied": {
                    "rssi_threshold": rssi_threshold,
                    "device_type": device_type
                },
                "timestamp": result['timestamp']
            }
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Failed to get devices: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/scan/wifi/devices/<mac_address>/analyze', methods=['GET'])
def analyze_wifi_device(mac_address):
    """Get detailed analysis for a specific WiFi device"""
    try:
        sniffer = get_wifi_sniffer()
        result = sniffer.get_device_analysis(mac_address)
        
        if result['status'] == 'success':
            return jsonify({
                "success": True,
                "message": f"Analysis completed for {mac_address}",
                "data": result['analysis']
            })
        else:
            return jsonify({
                "success": False,
                "message": result['message'],
                "data": {}
            }), 404
            
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Device analysis failed: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/scan/wifi/access-points', methods=['GET'])
def get_discovered_access_points():
    """Get all discovered access points from passive monitoring"""
    try:
        include_details = request.args.get('include_details', 'true').lower() == 'true'
        security_type = request.args.get('security_type')
        channel = request.args.get('channel', type=int)
        
        sniffer = get_wifi_sniffer()
        result = sniffer.get_access_points(include_details=include_details)
        
        access_points = result['access_points']
        
        # Apply filters
        if security_type:
            access_points = {
                bssid: ap for bssid, ap in access_points.items()
                if ap.get('security', {}).get('security_level', '').lower() == security_type.lower()
            }
        
        if channel is not None:
            access_points = {
                bssid: ap for bssid, ap in access_points.items()
                if ap.get('channel') == channel
            }
        
        return jsonify({
            "success": True,
            "message": f"Found {len(access_points)} access points",
            "data": {
                "access_points": access_points,
                "total_count": len(access_points),
                "filters_applied": {
                    "security_type": security_type,
                    "channel": channel
                },
                "timestamp": result['timestamp']
            }
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Failed to get access points: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/scan/wifi/security-summary', methods=['GET'])
def get_wifi_security_summary():
    """Get WiFi security analysis summary"""
    try:
        sniffer = get_wifi_sniffer()
        result = sniffer.get_security_summary()
        
        return jsonify({
            "success": True,
            "message": "Security summary generated",
            "data": result['security_summary']
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Failed to get security summary: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/scan/wifi/export', methods=['POST'])
def export_wifi_analysis():
    """Export WiFi analysis data"""
    try:
        data = request.get_json() or {}
        export_format = data.get('format', 'json')
        
        sniffer = get_wifi_sniffer()
        filename = sniffer.export_analysis(export_format=export_format)
        
        if filename:
            return jsonify({
                "success": True,
                "message": f"Analysis exported to {filename}",
                "data": {
                    "filename": filename,
                    "format": export_format
                }
            })
        else:
            return jsonify({
                "success": False,
                "message": "Export failed",
                "data": {}
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Export failed: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/scan/wifi/interfaces', methods=['GET'])
def get_wifi_interfaces():
    """Get available WiFi interfaces for monitoring"""
    try:
        sniffer = get_wifi_sniffer()
        interfaces = sniffer.find_wifi_interfaces()
        
        return jsonify({
            "success": True,
            "message": f"Found {len(interfaces)} WiFi interfaces",
            "data": {
                "interfaces": interfaces,
                "platform": sniffer.monitor_interface,
                "monitor_mode_supported": os.name == 'posix'  # Linux/Unix
            }
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Failed to get interfaces: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/scan/wifi/clear', methods=['POST'])
def clear_wifi_data():
    """Clear all WiFi monitoring data"""
    try:
        sniffer = get_wifi_sniffer()
        sniffer.clear_data()
        
        return jsonify({
            "success": True,
            "message": "All WiFi monitoring data cleared",
            "data": {}
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Failed to clear data: {str(e)}",
            "data": {}
        }), 500

# ================================
# WPA3 SECURITY ANALYSIS API ENDPOINTS
# ================================

# Global WiFiHacker instance (temporarily disabled)
wifi_hacker = None

def get_wifi_hacker():
    """Get or create WiFiHacker instance"""
    global wifi_hacker
    if wifi_hacker is None:
        # wifi_hacker = WiFiHacker()  # Temporarily disabled for faster startup
        return None
    return wifi_hacker

@app.route('/api/wifi/security/analyze', methods=['POST'])
def analyze_wifi_security():
    """Analyze WiFi network security with WPA3 capabilities"""
    try:
        data = request.get_json()
        ssid = data.get('ssid')
        encryption_type = data.get('encryption_type', 'Unknown')
        bssid = data.get('bssid')
        signal_strength = data.get('signal_strength')
        
        if not ssid:
            return jsonify({
                "success": False,
                "message": "SSID is required",
                "data": {}
            }), 400
        
        hacker = get_wifi_hacker()
        
        # Perform WPA3 security analysis
        additional_info = {
            'bssid': bssid,
            'signal_strength': signal_strength
        }
        
        analysis_result = hacker.wpa3_analyzer.analyze_network_security(
            ssid, encryption_type, additional_info
        )
        
        return jsonify({
            "success": True,
            "message": "Security analysis completed",
            "data": {
                "ssid": ssid,
                "encryption_type": encryption_type,
                "security_level": analysis_result.security_level,
                "risk_level": analysis_result.risk_level,
                "vulnerable": analysis_result.vulnerable,
                "future_proof": analysis_result.future_proof,
                "migration_urgency": getattr(analysis_result, 'migration_urgency', 'N/A'),
                "vulnerabilities": analysis_result.vulnerabilities,
                "recommendations": analysis_result.recommendations,
                "audit_results": analysis_result.audit_results,
                "analysis_timestamp": datetime.now().isoformat()
            }
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Security analysis failed: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/wifi/password/analyze', methods=['POST'])
def analyze_password_strength():
    """Analyze password strength with advanced intelligence"""
    try:
        data = request.get_json()
        password = data.get('password')
        ssid = data.get('ssid', '')
        location = data.get('location', '')
        
        if not password:
            return jsonify({
                "success": False,
                "message": "Password is required",
                "data": {}
            }), 400
        
        hacker = get_wifi_hacker()
        
        # Prepare network context
        network_context = {
            'ssid': ssid,
            'location': location
        }
        
        # Perform comprehensive password analysis
        analysis_result = hacker.password_analyzer.comprehensive_password_analysis(
            password, network_context
        )
        
        return jsonify({
            "success": True,
            "message": "Password analysis completed",
            "data": {
                "password_length": len(password),
                "overall_risk": analysis_result.overall_risk,
                "strength_score": analysis_result.strength_score,
                "max_score": 4,
                "entropy_score": round(analysis_result.entropy_score, 2),
                "breach_status": analysis_result.breach_result,
                "pattern_analysis": analysis_result.pattern_analysis,
                "contextual_analysis": analysis_result.contextual_analysis,
                "crack_time_estimate": analysis_result.crack_time_estimate,
                "recommendations": analysis_result.recommendations,
                "analysis_timestamp": datetime.now().isoformat()
            }
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Password analysis failed: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/wifi/password/check-breach', methods=['POST'])
def check_password_breach():
    """Check if password has been found in data breaches"""
    try:
        data = request.get_json()
        password = data.get('password')
        
        if not password:
            return jsonify({
                "success": False,
                "message": "Password is required",
                "data": {}
            }), 400
        
        hacker = get_wifi_hacker()
        
        # Check breach database
        breach_result = hacker.password_analyzer.check_breach_database(password)
        
        return jsonify({
            "success": True,
            "message": "Breach check completed",
            "data": {
                "found_in_breach": breach_result['found'],
                "breach_count": breach_result['count'],
                "risk_level": breach_result.get('risk_level', 'Unknown'),
                "classification": breach_result.get('risk_level', 'Unknown'),
                "check_timestamp": datetime.now().isoformat()
            }
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Breach check failed: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/wifi/security/wpa3-audit', methods=['POST'])
def perform_wpa3_audit():
    """Perform comprehensive WPA3 security audit"""
    try:
        data = request.get_json()
        ssid = data.get('ssid')
        
        if not ssid:
            return jsonify({
                "success": False,
                "message": "SSID is required",
                "data": {}
            }), 400
        
        hacker = get_wifi_hacker()
        
        # Perform WPA3 audit
        audit_result = hacker.wpa3_analyzer._perform_wpa3_audit(ssid)
        
        return jsonify({
            "success": True,
            "message": "WPA3 audit completed",
            "data": {
                "ssid": ssid,
                "audit_results": audit_result,
                "audit_timestamp": datetime.now().isoformat()
            }
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"WPA3 audit failed: {str(e)}",
            "data": {}
        }), 500

@app.route('/api/wifi/security/migration-check', methods=['POST'])
def check_migration_urgency():
    """Check WPA2 to WPA3 migration urgency"""
    try:
        data = request.get_json()
        networks = data.get('networks', [])
        
        if not networks:
            return jsonify({
                "success": False,
                "message": "Network list is required",
                "data": {}
            }), 400
        
        hacker = get_wifi_hacker()
        migration_analysis = []
        
        for network in networks:
            ssid = network.get('ssid')
            encryption = network.get('encryption_type', 'Unknown')
            
            if 'WPA2' in encryption.upper():
                analysis = hacker.wpa3_analyzer.analyze_network_security(ssid, encryption)
                migration_analysis.append({
                    'ssid': ssid,
                    'current_encryption': encryption,
                    'migration_urgency': getattr(analysis, 'migration_urgency', 'Unknown'),
                    'risk_level': analysis.risk_level,
                    'vulnerable': analysis.vulnerable
                })
        
        return jsonify({
            "success": True,
            "message": "Migration analysis completed",
            "data": {
                "total_networks": len(networks),
                "wpa2_networks": len(migration_analysis),
                "migration_analysis": migration_analysis,
                "analysis_timestamp": datetime.now().isoformat()
            }
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Migration check failed: {str(e)}",
            "data": {}
        }), 500


# ================================
# ================================
# WIFI PASSWORD CRACKING API ENDPOINTS
# ================================

# Global variable to store the password cracker instance
wifi_cracker = None

def get_wifi_cracker():
    """Get or create WiFi password cracker instance"""
    global wifi_cracker
    if wifi_cracker is None:
        # wifi_cracker = WiFiHacker()  # Temporarily disabled for faster startup
        return None
    return wifi_cracker

@app.route('/api/wifi/crack/ai', methods=['POST'])
def crack_wifi_password_ai():
    """Crack WiFi password using AI pattern analysis"""
    try:
        data = request.json
        ssid = data.get('ssid', '')
        bssid = data.get('bssid', '')
        security = data.get('security', '')
        
        if not ssid:
            return jsonify({
                "success": False,
                "message": "SSID is required"
            }), 400
        
        cracker = get_wifi_cracker()
        
        # Create network info dictionary
        network_info = {
            'ssid': ssid,
            'bssid': bssid,
            'security': security
        }
        
        # Generate AI-based wordlist
        ai_wordlist = cracker.generate_ai_wordlist(network_info)
        
        # Simulate AI attack with pattern analysis
        password = cracker.ai_pattern_attack(network_info, max_attempts=1000)
        
        if password:
            return jsonify({
                "success": True,
                "password": password,
                "method": "AI Pattern Analysis",
                "wordlist_size": len(ai_wordlist),
                "message": f"Password found using AI analysis: {password}"
            })
        else:
            return jsonify({
                "success": False,
                "message": "AI analysis could not find password",
                "wordlist_size": len(ai_wordlist)
            })
            
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"AI attack failed: {str(e)}"
        }), 500

@app.route('/api/wifi/crack/dictionary', methods=['POST'])
def crack_wifi_password_dictionary():
    """Crack WiFi password using dictionary attack"""
    try:
        data = request.json
        ssid = data.get('ssid', '')
        bssid = data.get('bssid', '')
        
        if not ssid:
            return jsonify({
                "success": False,
                "message": "SSID is required"
            }), 400
        
        cracker = get_wifi_cracker()
        
        # Create network info dictionary
        network_info = {
            'ssid': ssid,
            'bssid': bssid
        }
        
        # Perform dictionary attack
        password = cracker.dictionary_attack(network_info, max_attempts=2000)
        
        if password:
            return jsonify({
                "success": True,
                "password": password,
                "method": "Dictionary Attack",
                "message": f"Password found using dictionary attack: {password}"
            })
        else:
            return jsonify({
                "success": False,
                "message": "Dictionary attack could not find password"
            })
            
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Dictionary attack failed: {str(e)}"
        }), 500

@app.route('/api/wifi/crack/hybrid', methods=['POST'])
def crack_wifi_password_hybrid():
    """Crack WiFi password using hybrid attack"""
    try:
        data = request.json
        ssid = data.get('ssid', '')
        bssid = data.get('bssid', '')
        security = data.get('security', '')
        
        if not ssid:
            return jsonify({
                "success": False,
                "message": "SSID is required"
            }), 400
        
        cracker = get_wifi_cracker()
        
        # Create network info dictionary
        network_info = {
            'ssid': ssid,
            'bssid': bssid,
            'security': security
        }
        
        # Perform hybrid attack
        password = cracker.hybrid_attack(network_info, max_attempts=1500)
        
        if password:
            return jsonify({
                "success": True,
                "password": password,
                "method": "Hybrid Attack",
                "message": f"Password found using hybrid approach: {password}"
            })
        else:
            return jsonify({
                "success": False,
                "message": "Hybrid attack could not find password"
            })
            
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Hybrid attack failed: {str(e)}"
        }), 500

@app.route('/api/wifi/crack/bruteforce', methods=['POST'])
def crack_wifi_password_bruteforce():
    """Crack WiFi password using smart brute force"""
    try:
        data = request.json
        ssid = data.get('ssid', '')
        bssid = data.get('bssid', '')
        
        if not ssid:
            return jsonify({
                "success": False,
                "message": "SSID is required"
            }), 400
        
        cracker = get_wifi_cracker()
        
        # Create network info dictionary
        network_info = {
            'ssid': ssid,
            'bssid': bssid
        }
        
        # Perform smart brute force attack
        password = cracker.smart_bruteforce(network_info, max_length=12, max_attempts=3000)
        
        if password:
            return jsonify({
                "success": True,
                "password": password,
                "method": "Smart Brute Force",
                "message": f"Password found using brute force: {password}"
            })
        else:
            return jsonify({
                "success": False,
                "message": "Brute force attack could not find password"
            })
            
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Brute force attack failed: {str(e)}"
        }), 500

@app.route('/api/wifi/crack/multi', methods=['POST'])
def crack_wifi_password_multi():
    """Crack WiFi password using multi-method attack"""
    try:
        data = request.json
        ssid = data.get('ssid', '')
        bssid = data.get('bssid', '')
        security = data.get('security', '')
        
        if not ssid:
            return jsonify({
                "success": False,
                "message": "SSID is required"
            }), 400
        
        cracker = get_wifi_cracker()
        
        # Create network info dictionary
        network_info = {
            'ssid': ssid,
            'bssid': bssid,
            'security': security
        }
        
        # Perform multi-method attack
        result = cracker.multi_method_attack(network_info)
        
        if result['success']:
            return jsonify({
                "success": True,
                "password": result['password'],
                "method": result['method'],
                "attempts": result['attempts'],
                "time_taken": result['time_taken'],
                "message": f"Password found using {result['method']}: {result['password']}"
            })
        else:
            return jsonify({
                "success": False,
                "message": "Multi-method attack could not find password",
                "methods_tried": result.get('methods_tried', []),
                "total_attempts": result.get('total_attempts', 0)
            })
            
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Multi-method attack failed: {str(e)}"
        }), 500

@app.route('/api/wifi/crack/analyze', methods=['POST'])
def analyze_wifi_password():
    """Analyze WiFi password strength and provide insights"""
    try:
        data = request.json
        password = data.get('password', '')
        
        if not password:
            return jsonify({
                "success": False,
                "message": "Password is required"
            }), 400
        
        cracker = get_wifi_cracker()
        
        # Analyze password strength
        analysis = cracker.analyze_password_strength(password)
        
        return jsonify({
            "success": True,
            "analysis": analysis,
            "message": "Password analysis completed"
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Password analysis failed: {str(e)}"
        }), 500

@app.route('/api/wifi/crack/wordlist', methods=['POST'])
def generate_wifi_wordlist():
    """Generate custom wordlist for WiFi network"""
    try:
        data = request.json
        ssid = data.get('ssid', '')
        bssid = data.get('bssid', '')
        additional_info = data.get('additional_info', {})
        
        if not ssid:
            return jsonify({
                "success": False,
                "message": "SSID is required"
            }), 400
        
        cracker = get_wifi_cracker()
        
        # Create network info dictionary
        network_info = {
            'ssid': ssid,
            'bssid': bssid,
            **additional_info
        }
        
        # Generate custom wordlist
        wordlist = cracker.generate_ai_wordlist(network_info)
        
        return jsonify({
            "success": True,
            "wordlist": wordlist[:100],  # Return first 100 passwords for preview
            "total_count": len(wordlist),
            "message": f"Generated {len(wordlist)} password candidates"
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Wordlist generation failed: {str(e)}"
        }), 500


if __name__ == "__main__":
    try:
        print("🚀 Starting Jarvish AI Assistant...")
        
        # Debug for auto-reload during development
        app.run(debug=True)
        
    except KeyboardInterrupt:
        print("\n🛑 Shutting down Jarvish AI Assistant...")
        print("✅ Cleanup completed. Goodbye!")
    except Exception as e:
        print(f"❌ Error starting application: {e}")





