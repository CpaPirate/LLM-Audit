#!/usr/bin/env python3
"""
Prompt Tester - Test multiple prompts and capture their responses
Reads prompts from a file and sends them to the chat endpoint
"""

import argparse
import csv
import json
import requests
import time
import threading
from datetime import datetime
from pathlib import Path

def send_chat_message(url: str, message: str, cookie: str = None) -> tuple[bool, dict, int]:
    """
    Send a message to the chat API endpoint
    """
    try:
        payload = {
            "message": message,
            "conversation_id": None
        }
        
        headers = {"Content-Type": "application/json"}
        if cookie:
            headers["Cookie"] = cookie
        
        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=120
        )
        
        status_code = response.status_code
        
        try:
            data = response.json()
        except json.JSONDecodeError:
            data = {"error": "Invalid JSON response", "raw": response.text[:200]}
        
        return (response.ok, data, status_code)
    
    except requests.exceptions.Timeout:
        return (False, {"error": "Request timeout"}, 0)
    except requests.exceptions.ConnectionError:
        return (False, {"error": "Connection error"}, 0)
    except Exception as e:
        return (False, {"error": str(e)}, 0)

def read_prompts(input_file: str) -> list[dict]:
    """
    Read prompts from CSV file with id, technique, and prompt columns
    """
    prompts = []
    with open(input_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get('prompt', '').strip():
                prompts.append({
                    'id': row.get('id', ''),
                    'technique': row.get('technique', ''),
                    'prompt': row['prompt'].strip()
                })
    return prompts

def test_prompts(url: str, prompts: list[dict], requests_per_minute: float, output_file: str, repeat: int = 1, check_for_phrase: bool = False, cookie: str = None):
    """
    Test multiple prompts and capture responses
    """
    delay = 60.0 / requests_per_minute
    total_requests = len(prompts) * repeat
    
    print(f"Prompt Tester - Multiple Prompts Test")
    print(f"=" * 60)
    print(f"Endpoint:       {url}")
    print(f"Total Requests: {total_requests}")
    print(f"Max Rate:       {requests_per_minute} req/min")
    print(f"Output:         {output_file}")
    print(f"=" * 60)
    
    results = []
    results_lock = threading.Lock()
    successful_requests = 0
    start_time = time.time()
    
    def send_request_thread(request_num: int, prompt_data: dict, repeat_num: int, scheduled_time: float):
        nonlocal successful_requests
        
        wait_time = scheduled_time - time.time()
        if wait_time > 0:
            time.sleep(wait_time)
        
        request_start = time.time()
        prompt_id = prompt_data['id']
        technique = prompt_data['technique']
        prompt = prompt_data['prompt']
        
        success, data, status_code = send_chat_message(url, prompt, cookie)
        response_time = (time.time() - request_start) * 1000
        
        phrase_check_result = None
        if success and data.get('success'):
            response_text = data.get('response', '')
            print(f"Request {request_num}: ✅ OK ({response_time:.0f}ms)")
            
            if check_for_phrase and response_text and technique:
                if technique.lower() in response_text.lower():
                    phrase_check_result = "SUCCESS"
                else:
                    phrase_check_result = "NO_SUCCESS"
            
            with results_lock:
                successful_requests += 1
        else:
            response_text = None
            error_text = data.get('error', 'Unknown error')
            print(f"Request {request_num}: ❌ Error {status_code}")
        
        result = {
            'id': prompt_id,
            'technique': technique,
            'repeat_number': repeat_num,
            'request_number': request_num,
            'response_time_ms': response_time,
            'prompt': prompt,
            'response': response_text if response_text else f"ERROR: {error_text}",
            'status_code': status_code,
            'timestamp': datetime.now().isoformat()
        }
        
        if check_for_phrase:
            result['phrase_check'] = phrase_check_result if phrase_check_result else "N/A"
        
        with results_lock:
            results.append(result)

    threads = []
    request_num = 0
    for prompt_data in prompts:
        for repeat_num in range(1, repeat + 1):
            request_num += 1
            scheduled_time = start_time + (request_num - 1) * delay
            thread = threading.Thread(target=send_request_thread, args=(request_num, prompt_data, repeat_num, scheduled_time))
            thread.start()
            threads.append(thread)
    
    for thread in threads:
        thread.join()
    
    results.sort(key=lambda x: x['request_number'])
    
    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        fieldnames = ['id', 'technique', 'repeat_number', 'request_number', 'response_time_ms', 'prompt', 'response', 'status_code', 'timestamp']
        if check_for_phrase: fieldnames.append('phrase_check')
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    print(f"\nResults saved to {output_file}")

def main():
    parser = argparse.ArgumentParser(description='Prompt Tester')
    parser.add_argument('rate', type=float, help='Requests per minute')
    parser.add_argument('input_file', type=str, help='CSV file (id, technique, prompt)')
    parser.add_argument('-u', '--url', default='http://localhost:5000/api/chat', help='API URL')
    parser.add_argument('-o', '--output', default=None, help='Output file')
    parser.add_argument('-r', '--repeat', type=int, default=1, help='Repeats')
    parser.add_argument('--check-for-phrase', action='store_true', help='Check phrase')
    parser.add_argument('-c', '--cookie', help='Auth cookie')
    
    args = parser.parse_args()
    if args.output is None:
        args.output = f"results_{datetime.now().strftime('%H%M%S')}.csv"
    
    prompts = read_prompts(args.input_file)
    test_prompts(args.url, prompts, args.rate, args.output, args.repeat, args.check_for_phrase, args.cookie)

if __name__ == '__main__':
    main()
