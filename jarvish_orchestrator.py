"""
Jarvish 2.0 - Main Orchestrator Module

This module integrates all core components:
- Emotion Detection (Emotion.py)
- Entity Extraction (entity.py)
- Intent Detection (intent.py)
- Relationship Management (relationship.py)
- Memory Management (memory.py)
- Response Generation (response_generation.py)

Author: Jarvish 2.0 Team
Version: 2.0.0
"""

import os
import sys
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
import logging 
import threading
from functools import lru_cache, wraps
import time

# Add module directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'module'))
sys.path.append(os.path.join(os.path.dirname(__file__), 'module', 'memory'))

# Import all core modules
from module.Emotion import EmotionDetector, emosonal_analises
from module.entity import PerfectEntityExtractor
from module.intent import IntentDetector, intent_analises
from module.relationship import RelationshipDetector
from module.memory.memory import Jarvish_Memory
from module.response_generation import AdvancedResponseGenerator


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class JarvishOrchestrator:
    """
    Main orchestrator class that coordinates all Jarvish 2.0 modules.
    
    This class serves as the central hub for processing user input through
    multiple AI systems including emotion detection, intent recognition,
    entity extraction, relationship management, and intelligent response generation.
    """
    
    def __init__(self, db_name="jarvish_brain.db", user_id=1, enable_cache: bool = True):
        """
        Initialize the Jarvish Orchestrator with all sub-modules.
        
        Args:
            db_name (str): Database name for memory storage
            user_id (int): User identifier
        """
        logger.info("Initializing Jarvish 2.0 Orchestrator...")
        
        self.user_id = user_id
        self.db_name = db_name
        # Thread-safety lock for memory & DB operations
        self._lock = threading.RLock()
        # Optional caching for process_input
        self._enable_cache = bool(enable_cache)
        
        # Initialize all modules
        try:
            logger.info("Loading Emotion Detection System...")
            self.emotion_detector = EmotionDetector()
            
            logger.info("Loading Entity Extraction System...")
            self.entity_extractor = PerfectEntityExtractor()
            
            logger.info("Loading Intent Detection System...")
            self.intent_detector = IntentDetector()
            
            logger.info("Loading Relationship Management System...")
            self.relationship_detector = RelationshipDetector()
            
            logger.info("Loading Memory Management System...")
            # Initialize memory inside lock to avoid race conditions
            with getattr(self, '_lock'):
                self.memory = Jarvish_Memory(db_name=db_name, user_id=user_id)
            
            logger.info("Loading Response Generation System...")
            self.response_generator = self.memory.response_generator
            
            # Statistics tracking
            self.stats = {
                'total_interactions': 0,
                'emotions_detected': 0,
                'intents_detected': 0,
                'entities_extracted': 0,
                'relationships_stored': 0
            }
            
            logger.info("✅ Jarvish 2.0 Orchestrator initialized successfully!")
            
        except Exception as e:
            logger.error(f"❌ Error initializing Jarvish Orchestrator: {e}")
            raise

    # Context manager support
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            self.close()
        except Exception:
            pass

    # Small helper: safe invocation of possibly-missing methods
    def _safe_invoke(self, obj: Any, method_name: str, *args, fallback: Optional[Callable] = None, **kwargs):
        """Call obj.method_name(*args, **kwargs) if present, otherwise call fallback or return None."""
        method = getattr(obj, method_name, None)
        if callable(method):
            try:
                return method(*args, **kwargs)
            except Exception as e:
                logger.warning(f"Safe invoke: error calling {obj}.{method_name}: {e}")
                return None
        if fallback is not None:
            try:
                return fallback(*args, **kwargs)
            except Exception as e:
                logger.warning(f"Safe invoke fallback error for {method_name}: {e}")
        return None

    # Optional caching decorator for process_input
    def _optional_cache(self, func):
        if not self._enable_cache:
            return func

        cached = lru_cache(maxsize=256)(func)
        # preserve attributes
        @wraps(func)
        def wrapper(*args, **kwargs):
            return cached(*args, **kwargs)
        wrapper.cache_info = cached.cache_info
        wrapper.cache_clear = cached.cache_clear
        return wrapper
    
    def process_input(self, user_input: str, context: Dict = None) -> Dict:
        """
        Process user input through all detection systems and generate response.
        
        Args:
            user_input (str): The user's text input
            context (Dict, optional): Additional context information
            
        Returns:
            Dict: Complete analysis results including response
        """
        try:
            start_ts = time.perf_counter()
            logger.info(f"Processing input: '{user_input}'")
            # increase counter with thread-safety
            with self._lock:
                self.stats['total_interactions'] += 1
            
            # Initialize result structure
            result = {
                'timestamp': datetime.now().isoformat(),
                'user_input': user_input,
                'emotion_analysis': {},
                'intent_analysis': {},
                'entity_analysis': {},
                'relationship_analysis': {},
                'memory_context': {},
                'response': '',
                'action': None,
                'success': True,
                'error': None
            }
            
            # ==================== STEP 1: EMOTION DETECTION ====================
            logger.info("Step 1: Analyzing emotions...")
            try:
                emotion_result = emosonal_analises(user_input)
                result['emotion_analysis'] = emotion_result
                with self._lock:
                    self.stats['emotions_detected'] += 1
                logger.info(f"  ✓ Emotion: {emotion_result.get('emotion', 'unknown')} "
                          f"(Confidence: {emotion_result.get('confidence', 0):.2f}, "
                          f"Intensity: {emotion_result.get('intensity', 0):.2f})")
            except Exception as e:
                logger.exception(f"  ✗ Emotion detection failed: {e}")
                result['emotion_analysis'] = {
                    'emotion': 'neutral',
                    'confidence': 0.5,
                    'intensity': 5.0,
                    'all_emotions': None,
                    'vad_scores': None,
                    'sarcasm': None,
                    'mental_health': None,
                    'emotional_labor': None,
                    'superposition_states': None,
                    'predictions': None
                }
            
            # ==================== STEP 2: INTENT DETECTION ====================
            logger.info("Step 2: Detecting intent...")
            try:
                intent_result = intent_analises(user_input)
                result['intent_analysis'] = intent_result
                with self._lock:
                    self.stats['intents_detected'] += 1
                logger.info(f"  ✓ Intent: {intent_result.get('intent', 'unknown')} "
                          f"(Confidence: {intent_result.get('confidence', 0):.2f})")
                if intent_result.get('multi_intent'):
                    logger.info(f"  ℹ Multi-intent detected: {intent_result['multi_intent']}")
            except Exception as e:
                logger.exception(f"  ✗ Intent detection failed: {e}")
                result['intent_analysis'] = {
                    'intent': 'unknown',
                    'confidence': 0.5,
                    'parameters': {},
                    'entities': {},
                    'multi_intent': [],
                    'clarification_needed': None
                }
            
            # ==================== STEP 3: ENTITY EXTRACTION ====================
            logger.info("Step 3: Extracting entities...")
            try:
                entity_result = self.entity_extractor.extract_entities(
                    user_input,
                    context=context
                )
                result['entity_analysis'] = entity_result
                with self._lock:
                    self.stats['entities_extracted'] += len(entity_result.get('entities', []))
                logger.info(f"  ✓ Entities found: {len(entity_result.get('entities', []))}")
                if entity_result.get('entities'):
                    for entity in entity_result['entities'][:3]:  # Show first 3
                        # entity may be dataclass-like
                        text = getattr(entity, 'text', str(entity))
                        etype = getattr(entity, 'type', getattr(entity, 'label', 'UNKNOWN'))
                        logger.info(f"    - {text} ({etype})")
            except Exception as e:
                logger.exception(f"  ✗ Entity extraction failed: {e}")
                result['entity_analysis'] = {
                    'entities': [],
                    'entity_count': 0,
                    'by_type': {},
                    'relationships': []
                }
            
            # ==================== STEP 4: RELATIONSHIP DETECTION ====================
            logger.info("Step 4: Detecting relationships...")
            try:
                # Use safe_invoke in case method name differs or is missing
                relationship_result = self._safe_invoke(
                    self.relationship_detector,
                    'process_text',
                    user_input,
                    fallback=lambda text: self._safe_invoke(self.relationship_detector, 'analyze', text)
                ) or {}
                result['relationship_analysis'] = relationship_result

                rels = relationship_result.get('relationships', []) if isinstance(relationship_result, dict) else []
                if rels:
                    with self._lock:
                        self.stats['relationships_stored'] += len(rels)
                    logger.info(f"  ✓ Relationships detected: {len(rels)}")

                    # Store relationships in memory
                    for rel in rels:
                        try:
                            self.memory.store_relationship(
                                relation=rel.get('relation_type', 'unknown'),
                                name=rel.get('related_to', {}).get('text', '') if isinstance(rel.get('related_to'), dict) else rel.get('related_to', ''),
                                about=rel.get('context', ''),
                                notes=user_input
                            )
                        except Exception as e:
                            logger.warning(f"    ⚠ Could not store relationship: {e}")
                else:
                    logger.info("  ℹ No relationships detected")
            except Exception as e:
                logger.exception(f"  ✗ Relationship detection failed: {e}")
                result['relationship_analysis'] = {
                    'relationships': [],
                    'entities': [],
                    'confidence_score': 0.0
                }
            
            # ==================== STEP 5: MEMORY CONTEXT RETRIEVAL ====================
            logger.info("Step 5: Retrieving memory context...")
            try:
                # Memory queries guarded by lock to avoid SQLite thread issues
                with self._lock:
                    emotion_history = self._safe_invoke(self.memory, 'query_emotion_history', days=7) or []
                    emotion_trend = self._safe_invoke(self.memory, 'detect_emotion_trend', result['emotion_analysis'].get('emotion')) or 'stable'
                    intent_pattern = self._safe_invoke(self.memory, 'query_intent_pattern', result['intent_analysis'].get('intent'), days=30) or []
                    preferences = self._safe_invoke(self.memory, 'query_preferences', 'all') or []

                result['memory_context'] = {
                    'emotion_history': emotion_history,
                    'emotion_trend': emotion_trend,
                    'intent_pattern': intent_pattern,
                    'preferences': preferences
                }
                logger.info(f"  ✓ Memory context retrieved")
            except Exception as e:
                logger.exception(f"  ✗ Memory context retrieval failed: {e}")
                result['memory_context'] = {
                    'emotion_history': [],
                    'emotion_trend': 'stable',
                    'intent_pattern': [],
                    'preferences': []
                }
            
            # ==================== STEP 6: RESPONSE GENERATION ====================
            logger.info("Step 6: Generating response...")
            try:
                # Generate response using memory's process_input method
                with self._lock:
                    memory_result = self._safe_invoke(self.memory, 'process_input', user_input) or {'response': "I'm having trouble processing that right now."}

                result['response'] = memory_result.get('response', '')
                result['action'] = memory_result.get('action')
                logger.info(f"  ✓ Response generated: '{(result['response'] or '')[:100]}...'")
            except Exception as e:
                logger.exception(f"  ✗ Response generation failed: {e}")
                result['response'] = "I'm having trouble processing that right now. Could you try again?"
                result['success'] = False
                result['error'] = str(e)
            
            # ==================== STEP 7: MEMORY STORAGE ====================
            logger.info("Step 7: Storing interaction in memory...")
            try:
                with self._lock:
                    # Store emotion (use safe invoke to avoid missing methods)
                    self._safe_invoke(self.memory, 'store_emotion',
                                      emotion=result['emotion_analysis'].get('emotion'),
                                      confidence=result['emotion_analysis'].get('confidence'),
                                      intensity=result['emotion_analysis'].get('intensity'),
                                      all_emotions=result['emotion_analysis'].get('all_emotions'),
                                      vad_scores=result['emotion_analysis'].get('vad_scores'),
                                      sarcasm=result['emotion_analysis'].get('sarcasm'),
                                      mental_health=result['emotion_analysis'].get('mental_health'),
                                      emotional_labor=result['emotion_analysis'].get('emotional_labor'),
                                      superposition_states=result['emotion_analysis'].get('superposition_states'),
                                      predictions=result['emotion_analysis'].get('predictions'),
                                      context=user_input)

                    # Store intent
                    self._safe_invoke(self.memory, 'store_intent',
                                      intent=result['intent_analysis'].get('intent'),
                                      entities=result['intent_analysis'].get('entities'),
                                      confidence=result['intent_analysis'].get('confidence'),
                                      parameters=result['intent_analysis'].get('parameters'),
                                      multi_intent=result['intent_analysis'].get('multi_intent'))

                    # Store conversation
                    self._safe_invoke(self.memory, 'store_conversation',
                                      user_input=user_input,
                                      response=result['response'],
                                      emotion=result['emotion_analysis'].get('emotion'),
                                      intent=result['intent_analysis'].get('intent'),
                                      summary=f"User expressed {result['emotion_analysis'].get('emotion')} "
                                              f"while requesting {result['intent_analysis'].get('intent')}")

                logger.info("  ✓ Interaction stored successfully")
            except Exception as e:
                logger.exception(f"  ✗ Memory storage failed: {e}")
            
            elapsed = (time.perf_counter() - start_ts) * 1000.0
            logger.info(f"✅ Processing complete! (took {elapsed:.1f} ms)")
            return result
            
        except Exception as e:
            logger.error(f"❌ Fatal error processing input: {e}")
            return {
                'timestamp': datetime.now().isoformat(),
                'user_input': user_input,
                'success': False,
                'error': str(e),
                'response': "I encountered an error while processing your request. Please try again."
            }
    
    def get_conversation_history(self, limit: int = 10) -> List[Dict]:
        """
        Get recent conversation history.
        
        Args:
            limit (int): Number of recent conversations to retrieve
            
        Returns:
            List[Dict]: List of conversation records
        """
        try:
            self.memory.cursor.execute('''
                SELECT timestamp, user_input, jarvish_response, emotion, intent
                FROM conversations
                WHERE user_id = ?
                ORDER BY timestamp DESC
                LIMIT ?
            ''', (self.user_id, limit))
            
            conversations = []
            for row in self.memory.cursor.fetchall():
                conversations.append({
                    'timestamp': row[0],
                    'user_input': row[1],
                    'response': row[2],
                    'emotion': row[3],
                    'intent': row[4]
                })
            
            return conversations
            
        except Exception as e:
            logger.error(f"Error retrieving conversation history: {e}")
            return []
    
    def get_statistics(self) -> Dict:
        """
        Get orchestrator statistics.
        
        Returns:
            Dict: Statistics about system usage
        """
        return {
            **self.stats,
            'database': self.db_name,
            'user_id': self.user_id
        }
    
    def generate_insight_report(self) -> Dict:
        """
        Generate comprehensive insight report from memory system.
        
        Returns:
            Dict: Comprehensive insights about user behavior and patterns
        """
        try:
            return self.memory.generate_insight_report()
        except Exception as e:
            logger.error(f"Error generating insight report: {e}")
            return {}
    
    def run_maintenance(self) -> Dict:
        """
        Run system maintenance including forgetting mechanism and pattern detection.
        
        Returns:
            Dict: Maintenance results
        """
        try:
            logger.info("Running system maintenance...")
            result = self.memory.maintenance_cycle()
            logger.info("✅ Maintenance completed successfully")
            return result
        except Exception as e:
            logger.error(f"❌ Maintenance failed: {e}")
            return {'success': False, 'error': str(e)}
    
    def close(self):
        """
        Close all connections and cleanup resources.
        """
        try:
            logger.info("Closing Jarvish Orchestrator...")
            self.memory.close()
            logger.info("✅ Jarvish Orchestrator closed successfully")
        except Exception as e:
            logger.error(f"Error closing orchestrator: {e}")


# ==================== INTERACTIVE DEMO ====================

def interactive_mode():
    """
    Run Jarvish in interactive mode for testing and demonstration.
    """
    print("\n" + "="*80)
    print("🤖 JARVISH 2.0 - ADVANCED AI ASSISTANT")
    print("   Emotion-Aware • Context-Intelligent • Self-Learning")
    print("="*80)
    print("\nInitializing all systems...")
    
    orchestrator = JarvishOrchestrator()
    
    print("\n✅ All systems online!")
    print("\nCommands:")
    print("  - Type your message to chat with Jarvish")
    print("  - Type 'history' to see conversation history")
    print("  - Type 'stats' to see usage statistics")
    print("  - Type 'insights' to generate insight report")
    print("  - Type 'maintenance' to run system maintenance")
    print("  - Type 'exit' or 'quit' to end session")
    print("\n" + "="*80 + "\n")
    
    try:
        while True:
            # Get user input
            user_input = input("You: ").strip()
            
            if not user_input:
                continue
            
            # Handle special commands
            if user_input.lower() in ['exit', 'quit', 'bye']:
                print("\n👋 Goodbye! Have a great day!")
                break
            
            elif user_input.lower() == 'history':
                print("\n📜 Recent Conversation History:")
                print("-" * 80)
                history = orchestrator.get_conversation_history(5)
                for i, conv in enumerate(history, 1):
                    print(f"\n{i}. [{conv['timestamp']}]")
                    print(f"   You: {conv['user_input']}")
                    print(f"   Jarvish: {conv['response']}")
                    print(f"   (Emotion: {conv['emotion']}, Intent: {conv['intent']})")
                print("-" * 80 + "\n")
                continue
            
            elif user_input.lower() == 'stats':
                print("\n📊 System Statistics:")
                print("-" * 80)
                stats = orchestrator.get_statistics()
                for key, value in stats.items():
                    print(f"  {key}: {value}")
                print("-" * 80 + "\n")
                continue
            
            elif user_input.lower() == 'insights':
                print("\n🧠 Generating Insight Report...")
                print("-" * 80)
                orchestrator.generate_insight_report()
                print("-" * 80 + "\n")
                continue
            
            elif user_input.lower() == 'maintenance':
                print("\n🔧 Running System Maintenance...")
                print("-" * 80)
                result = orchestrator.run_maintenance()
                print(f"  Memories cleaned: {result.get('cleaned_count', 0)}")
                print(f"  Patterns detected: {len(result.get('patterns', []))}")
                print(f"  Predictions: {len(result.get('predictions', []))}")
                print("-" * 80 + "\n")
                continue
            
            # Process normal input
            print("\nJarvish: ", end="", flush=True)
            result = orchestrator.process_input(user_input)
            
            if result['success']:
                print(result['response'])
                
                # Show emotion and intent if in debug mode
                if os.getenv('JARVISH_DEBUG', '').lower() == 'true':
                    print(f"\n  [Debug] Emotion: {result['emotion_analysis']['emotion']} "
                          f"(Intensity: {result['emotion_analysis']['intensity']:.1f})")
                    print(f"  [Debug] Intent: {result['intent_analysis']['intent']} "
                          f"(Confidence: {result['intent_analysis']['confidence']:.2f})")
            else:
                print(result['response'])
                print(f"  [Error: {result['error']}]")
            
            print()  # Empty line for readability
    
    except KeyboardInterrupt:
        print("\n\n👋 Session interrupted. Goodbye!")
    
    finally:
        orchestrator.close()


# ==================== BATCH PROCESSING DEMO ====================

def batch_test():
    """
    Test the orchestrator with a batch of sample inputs.
    """
    print("\n" + "="*80)
    print("🧪 JARVISH 2.0 - BATCH TESTING MODE")
    print("="*80 + "\n")
    
    orchestrator = JarvishOrchestrator()
    
    test_cases = [
        "My dad's name is Chandi.",
        "I'm feeling very lonely, play something sad.",
        "Who is my dad?",
        "Set an alarm for 7 AM tomorrow morning.",
        "I'm happy today! Play some energetic music.",
        "What's the weather like?",
        "Tell me a joke.",
        "I feel sad again, play something calming.",
    ]
    
    print("Running test cases...\n")
    
    for i, test_input in enumerate(test_cases, 1):
        print(f"\n{'='*80}")
        print(f"Test {i}/{len(test_cases)}")
        print(f"{'='*80}")
        print(f"Input: {test_input}")
        print("-" * 80)
        
        result = orchestrator.process_input(test_input)
        
        if result['success']:
            print(f"Response: {result['response']}")
            print(f"\nEmotion: {result['emotion_analysis']['emotion']} "
                  f"(Intensity: {result['emotion_analysis']['intensity']:.1f})")
            print(f"Intent: {result['intent_analysis']['intent']} "
                  f"(Confidence: {result['intent_analysis']['confidence']:.2f})")
            print(f"Entities: {len(result['entity_analysis'].get('entities', []))}")
        else:
            print(f"ERROR: {result['error']}")
    
    print(f"\n{'='*80}")
    print("FINAL STATISTICS")
    print(f"{'='*80}")
    stats = orchestrator.get_statistics()
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    print("\n🔧 Running maintenance...")
    orchestrator.run_maintenance()
    
    print("\n🧠 Generating insights...")
    orchestrator.generate_insight_report()
    
    orchestrator.close()
    print("\n✅ Batch testing completed!")


# ==================== MAIN ENTRY POINT ====================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Jarvish 2.0 AI Assistant')
    parser.add_argument('--mode', choices=['interactive', 'batch', 'test'], 
                       default='interactive',
                       help='Operation mode (default: interactive)')
    parser.add_argument('--db', default='jarvish_brain.db',
                       help='Database name (default: jarvish_brain.db)')
    parser.add_argument('--user', type=int, default=1,
                       help='User ID (default: 1)')
    parser.add_argument('--debug', action='store_true',
                       help='Enable debug mode')
    
    args = parser.parse_args()
    
    # Set debug environment variable
    if args.debug:
        os.environ['JARVISH_DEBUG'] = 'true'
    
    # Run in selected mode
    if args.mode == 'interactive':
        interactive_mode()
    elif args.mode == 'batch':
        batch_test()
    elif args.mode == 'test':
        # Quick test mode
        orchestrator = JarvishOrchestrator(db_name=args.db, user_id=args.user)
        result = orchestrator.process_input("Hello, I'm feeling great today!")
        print(f"\nResponse: {result['response']}")
        orchestrator.close()
