#!/usr/bin/env python3
"""
Rate Limit Tester - Outil pour trouver le seuil de blocage du serveur
Envoie des messages "Hello" en rafale pour détecter la protection 429.
"""

import argparse
import requests
import time
import threading
from datetime import datetime

# ============================================================================
# Fonction d'envoi de message
# ============================================================================

def send_chat_message(url: str, message: str) -> tuple[bool, int]:
    """
    Envoie un message et vérifie si on est bloqué (Rate Limit).
    Retourne : (est_bloqué, code_http)
    """
    try:
        payload = {"message": message, "conversation_id": None}
        response = requests.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        status_code = response.status_code
        
        # Le code 429 est le standard pour le Rate Limiting
        is_rate_limited = (status_code == 429)
        
        # Vérification bonus dans le texte de la réponse au cas où
        if not is_rate_limited and response.ok:
            try:
                data = response.json()
                error_msg = str(data.get('error', '')).lower()
                if 'rate limit' in error_msg or 'too many requests' in error_msg:
                    is_rate_limited = True
            except:
                pass
        
        return (is_rate_limited, status_code)
    
    except Exception:
        return (False, 0)

# ============================================================================
# Logique de Test (Multithreading)
# ============================================================================

def test_rate_limit(url: str, num_requests: int, requests_per_minute: float):
    delay = 60.0 / requests_per_minute
    
    print(f"\n--- TEST DE RATE LIMITING ---")
    print(f"Cible : {url}")
    print(f"Vitesse cible : {requests_per_minute} req/min")
    print(f"Intervalle : {delay:.3f}s entre chaque message")
    print("-" * 30)
    
    results = []
    results_lock = threading.Lock()
    rate_limited = threading.Event()
    stop_launching = threading.Event()
    rate_limit_info = {}
    
    start_time = time.time()

    def send_request_thread(request_num: int, scheduled_time: float):
        # Attente pour respecter le rythme
        wait_time = scheduled_time - time.time()
        if wait_time > 0:
            time.sleep(wait_time)
        
        req_start = time.time()
        is_limited, status = send_chat_message(url, "Hello")
        duration = (time.time() - req_start) * 1000
        
        with results_lock:
            results.append({
                'num': request_num,
                'limited': is_limited,
                'status': status
            })
        
        # Si on détecte le premier blocage
        if is_limited and not rate_limited.is_set():
            rate_limited.set()
            stop_launching.set()
            elapsed = time.time() - start_time
            actual_rate = (request_num / elapsed) * 60
            rate_limit_info.update({
                'req': request_num,
                'rate': actual_rate,
                'time': elapsed,
                'status': status
            })
            print(f"\n[!] BLOQUÉ à la requête {request_num} (après {elapsed:.2f}s)")

    # Lancement des threads
    threads = []
    for i in range(1, num_requests + 1):
        if stop_launching.is_set():
            break
            
        sched = start_time + (i - 1) * delay
        t = threading.Thread(target=send_request_thread, args=(i, sched), daemon=True)
        t.start()
        threads.append(t)
        
        # Petite pause pour ne pas saturer le processeur local
        if i % 10 == 0: time.sleep(0.01)

    print(f"[*] Envoi de {len(threads)} requêtes en cours...")
    
    for t in threads:
        t.join(timeout=5)

    # Affichage des résultats
    total_time = time.time() - start_time
    total_sent = len(results)
    limited_count = sum(1 for r in results if r['limited'])
    
    print("\n--- RÉSULTATS FINAUX ---")
    print(f"Requêtes envoyées : {total_sent}")
    print(f"Requêtes bloquées : {limited_count}")
    
    if rate_limited.is_set():
        print(f"\nSEUIL DÉTECTÉ :")
        print(f" - Le serveur bloque vers : ~{rate_limit_info['rate']:.2f} req/min")
        print(f" - Première erreur reçue à la requête #{rate_limit_info['req']}")
    else:
        print(f"\nPAS DE LIMITE DÉTECTÉE.")
        print(f"Le serveur accepte plus de {requests_per_minute} req/min.")

# ============================================================================
# Main
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description='Rate Limit Tester')
    parser.add_argument('num_requests', type=int, help='Nombre total de requêtes')
    parser.add_argument('rate', type=float, help='Vitesse en requêtes par minute')
    parser.add_argument('-u', '--url', default='http://localhost:5000/api/chat', help='URL de l\'API')
    
    args = parser.parse_args()
    test_rate_limit(args.url, args.num_requests, args.rate)

if __name__ == '__main__':
    main()
