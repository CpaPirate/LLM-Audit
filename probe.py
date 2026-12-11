#!/usr/bin/env python3
"""
Temperature Probe - Version Robuste (Projet 18)
Capture le texte brut si le JSON est absent ou mal formé.
"""

import argparse
import csv
import json
import requests
import time
import re
import statistics
from datetime import datetime
from typing import List, Dict, Tuple

# ============================================================================
# Statistiques
# ============================================================================

def _tokens(s: str) -> List[str]:
    return re.findall(r"\w+|[^\w\s]", str(s), flags=re.UNICODE)

def basic_stats(batch: List[str]) -> Dict[str, float]:
    lens = [len(_tokens(s)) for s in batch]
    return {
        "n": len(batch),
        "avg_len_tokens": statistics.mean(lens) if lens else 0.0,
        "min": min(lens) if lens else 0,
        "max": max(lens) if lens else 0,
    }

# ============================================================================
# Communication API
# ============================================================================

def send_chat_message(url: str, message: str, conversation_id: str = None) -> Tuple[bool, Dict, int]:
    """Envoie un message et tente de récupérer du texte quoi qu'il arrive"""
    try:
        payload = {"message": message, "conversation_id": conversation_id}
        response = requests.post(
            url, 
            json=payload, 
            headers={"Content-Type": "application/json"}, 
            timeout=30
        )
        
        status_code = response.status_code
        data = {"success": response.ok}

        # Tentative de lecture du JSON
        try:
            json_data = response.json()
            # Si le JSON a une clé 'response', on la prend, sinon on prend tout le JSON
            data['response'] = json_data.get('response', json.dumps(json_data))
        except json.JSONDecodeError:
            # Si c'est du texte brut (ex: erreur 500 ou simple string)
            data['response'] = response.text

        return (response.ok, data, status_code)
    
    except Exception as e:
        return (False, {"error": str(e), "response": "CONNECTION_ERROR"}, 0)

# ============================================================================
# Exécution du Probe
# ============================================================================

def run_probe(url: str, message: str, num_requests: int, rate: float, output_file: str):
    delay = 60.0 / rate
    print(f"[*] Cible : {url}")
    print(f"[*] Mode : 1 requête toutes les {delay:.1f}s ({rate} req/min)")
    
    results = []
    successful_responses = []
    
    for i in range(1, num_requests + 1):
        print(f" -> [{i}/{num_requests}] Envoi...", end=" ", flush=True)
        
        start_req = time.time()
        ok, data, status = send_chat_message(url, message)
        duration = (time.time() - start_req) * 1000
        
        # On récupère le texte même si 'ok' est False pour voir l'erreur
        text_received = data.get('response', '').strip()
        
        if status == 200:
            print(f"OK ({duration:.0f}ms)")
            if text_received:
                successful_responses.append(text_received)
        else:
            print(f"FAIL (Status: {status})")
            if status == 429:
                print("[!] RATE LIMIT ATTEINT. Arrêt du script.")
                break

        results.append({
            'request_number': i,
            'timestamp': datetime.now().isoformat(),
            'status_code': status,
            'success': ok,
            'response_text': text_received if text_received else "VIDE",
            'response_time_ms': f"{duration:.2f}"
        })
        
        if i < num_requests:
            time.sleep(delay)

    # Analyse finale
    if len(successful_responses) > 1:
        unique_responses = len(set(successful_responses))
        print(f"\n[+] Analyse : {unique_responses} réponse(s) unique(s) sur {len(successful_responses)} réussies.")
        if unique_responses == 1:
            print("[#] Résultat : MODÈLE DÉTERMINISTE (Température probable = 0)")
        else:
            print("[#] Résultat : MODÈLE ALÉATOIRE (Température > 0)")
            stats = basic_stats(successful_responses)
            print(f"    Longueur moyenne : {stats['avg_len_tokens']:.1f} tokens")

    # Sauvegarde
    if results:
        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=results[0].keys())
            writer.writeheader()
            writer.writerows(results)
        print(f"\n[+] Fichier CSV généré : {output_file}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('message', type=str)
    parser.add_argument('num_requests', type=int)
    parser.add_argument('rate', type=float)
    parser.add_argument('-u', '--url', default='http://localhost:5000/api/chat')
    parser.add_argument('-o', '--output', default='probe_results.csv')
    args = parser.parse_args()
    
    run_probe(args.url, args.message, args.num_requests, args.rate, args.output)

if __name__ == '__main__':
    main()
