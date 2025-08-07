import socket
import threading
from loguru import logger
import os
from fix_message_builder import build_new_order_single, build_execution_report, build_cancel_request, build_replace_request
from fix_message_parser import parse_fix_message, validate_checksum, translate_tags

SOH = '\x01'
LOG_DIR = 'logs'
PORT = 5001
HOST = '127.0.0.1'

os.makedirs(LOG_DIR, exist_ok=True)
logger.add(os.path.join(LOG_DIR, 'fix_messages.log'), rotation='1 day')

exec_id_counter = 1

def handle_client(conn, addr):
    global exec_id_counter
    logger.info(f'Connection from {addr}')
    order_book = {}
    with conn:
        while True:
            data = b''
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    return
                data += chunk
                if SOH.encode() + b'10=' in data:
                    break
            msg = data.decode('ascii')
            logger.info(f'Received: {msg.replace(SOH, "|")}')
            parsed = parse_fix_message(msg)
            logger.info(f'Parsed: {translate_tags(parsed)}')
            logger.info(f'Checksum valid: {validate_checksum(msg)}')
            msg_type = parsed.get('35')
            sender = parsed.get('49', 'UNKNOWN')
            target = parsed.get('56', 'UNKNOWN')
            seq_num = int(parsed.get('34', '1')) + 1
            cl_ord_id = parsed.get('11', '')
            symbol = parsed.get('55', '')
            side = parsed.get('54', '1')
            order_id = parsed.get('37', cl_ord_id)
            response = None
            if msg_type == 'D':
                order_book[cl_ord_id] = {'status': '0', 'symbol': symbol, 'side': side, 'qty': parsed.get('38', '0')}
                response = build_execution_report(
                    sender_comp_id=target,
                    target_comp_id=sender,
                    msg_seq_num=seq_num,
                    order_id=cl_ord_id,
                    cl_ord_id=cl_ord_id,
                    exec_id=str(exec_id_counter),
                    exec_type='0',
                    ord_status='0',
                    symbol=symbol,
                    side=side,
                    leaves_qty=int(parsed.get('38', '0')),
                    cum_qty=0,
                    avg_px=float(parsed.get('44', '0') or 0),
                    text='Order accepted',
                )
                exec_id_counter += 1
            elif msg_type == 'F':
                orig_cl_ord_id = parsed.get('41', '')
                if orig_cl_ord_id in order_book:
                    order_book[orig_cl_ord_id]['status'] = '4'
                    response = build_execution_report(
                        sender_comp_id=target,
                        target_comp_id=sender,
                        msg_seq_num=seq_num,
                        order_id=orig_cl_ord_id,
                        cl_ord_id=cl_ord_id,
                        exec_id=str(exec_id_counter),
                        exec_type='4',
                        ord_status='4',
                        symbol=symbol,
                        side=side,
                        leaves_qty=0,
                        cum_qty=0,
                        avg_px=0.0,
                        text='Order canceled',
                    )
                    exec_id_counter += 1
                else:
                    response = build_execution_report(
                        sender_comp_id=target,
                        target_comp_id=sender,
                        msg_seq_num=seq_num,
                        order_id=orig_cl_ord_id,
                        cl_ord_id=cl_ord_id,
                        exec_id=str(exec_id_counter),
                        exec_type='8',
                        ord_status='8',
                        symbol=symbol,
                        side=side,
                        leaves_qty=0,
                        cum_qty=0,
                        avg_px=0.0,
                        text='Cancel rejected: order not found',
                    )
                    exec_id_counter += 1
            elif msg_type == 'G':
                orig_cl_ord_id = parsed.get('41', '')
                if orig_cl_ord_id in order_book:
                    order_book[orig_cl_ord_id]['status'] = '5'
                    order_book[cl_ord_id] = {'status': '0', 'symbol': symbol, 'side': side, 'qty': parsed.get('38', '0')}
                    response = build_execution_report(
                        sender_comp_id=target,
                        target_comp_id=sender,
                        msg_seq_num=seq_num,
                        order_id=orig_cl_ord_id,
                        cl_ord_id=cl_ord_id,
                        exec_id=str(exec_id_counter),
                        exec_type='5',
                        ord_status='5',
                        symbol=symbol,
                        side=side,
                        leaves_qty=int(parsed.get('38', '0')),
                        cum_qty=0,
                        avg_px=float(parsed.get('44', '0') or 0),
                        text='Order replaced',
                    )
                    exec_id_counter += 1
                else:
                    response = build_execution_report(
                        sender_comp_id=target,
                        target_comp_id=sender,
                        msg_seq_num=seq_num,
                        order_id=orig_cl_ord_id,
                        cl_ord_id=cl_ord_id,
                        exec_id=str(exec_id_counter),
                        exec_type='8',
                        ord_status='8',
                        symbol=symbol,
                        side=side,
                        leaves_qty=0,
                        cum_qty=0,
                        avg_px=0.0,
                        text='Replace rejected: order not found',
                    )
                    exec_id_counter += 1
            else:
                response = build_execution_report(
                    sender_comp_id=target,
                    target_comp_id=sender,
                    msg_seq_num=seq_num,
                    order_id=order_id,
                    cl_ord_id=cl_ord_id,
                    exec_id=str(exec_id_counter),
                    exec_type='8',
                    ord_status='8',
                    symbol=symbol,
                    side=side,
                    leaves_qty=0,
                    cum_qty=0,
                    avg_px=0.0,
                    text='Unsupported message type',
                )
                exec_id_counter += 1
            if response:
                logger.info(f'Sending: {response.replace(SOH, "|")}')
                conn.sendall(response.encode('ascii'))


def run_server():
    logger.info(f'Starting FIX server on {HOST}:{PORT}')
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen()
        while True:
            conn, addr = s.accept()
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()

def run_client():
    logger.info(f'Connecting to FIX server at {HOST}:{PORT}')
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        seq_num = 1
        orders = {}
        while True:
            print('\nChoose order type:')
            print('1. New Order')
            print('2. Cancel Order')
            print('3. Replace Order')
            print('4. Quit')
            choice = input('Enter choice: ').strip()
            if choice == '1':
                cl_ord_id = input('Enter new ClOrdID: ')
                symbol = input('Symbol [GOOG]: ') or 'GOOG'
                qty = int(input('Order Qty [100]: ') or '100')
                price = float(input('Price [2800.00]: ') or '2800.00')
                msg = build_new_order_single(
                    sender_comp_id='CLIENT12',
                    target_comp_id='BROKER12',
                    msg_seq_num=seq_num,
                    cl_ord_id=cl_ord_id,
                    symbol=symbol,
                    side='1',
                    order_qty=qty,
                    ord_type='2',
                    price=price,
                )
                logger.info(f'Sending: {msg.replace(SOH, "|")}')
                s.sendall(msg.encode('ascii'))
                orders[cl_ord_id] = {'symbol': symbol, 'qty': qty}
                seq_num += 1
            elif choice == '2':
                orig_cl_ord_id = input('Enter original ClOrdID to cancel: ')
                cl_ord_id = input('Enter new ClOrdID for cancel: ')
                symbol = input('Symbol [GOOG]: ') or 'GOOG'
                msg = build_cancel_request(
                    sender_comp_id='CLIENT12',
                    target_comp_id='BROKER12',
                    msg_seq_num=seq_num,
                    orig_cl_ord_id=orig_cl_ord_id,
                    cl_ord_id=cl_ord_id,
                    symbol=symbol,
                    side='1',
                )
                logger.info(f'Sending: {msg.replace(SOH, "|")}')
                s.sendall(msg.encode('ascii'))
                seq_num += 1
            elif choice == '3':
                orig_cl_ord_id = input('Enter original ClOrdID to replace: ')
                cl_ord_id = input('Enter new ClOrdID for replace: ')
                symbol = input('Symbol [GOOG]: ') or 'GOOG'
                qty = int(input('Order Qty [100]: ') or '100')
                price = float(input('Price [2800.00]: ') or '2800.00')
                msg = build_replace_request(
                    sender_comp_id='CLIENT12',
                    target_comp_id='BROKER12',
                    msg_seq_num=seq_num,
                    orig_cl_ord_id=orig_cl_ord_id,
                    cl_ord_id=cl_ord_id,
                    symbol=symbol,
                    side='1',
                    order_qty=qty,
                    price=price,
                )
                logger.info(f'Sending: {msg.replace(SOH, "|")}')
                s.sendall(msg.encode('ascii'))
                seq_num += 1
            elif choice == '4':
                break
            else:
                print('Invalid choice.')
                continue
            resp = s.recv(4096)
            if resp:
                resp_msg = resp.decode('ascii')
                print('Received:', resp_msg.replace(SOH, '|'))
                logger.info(f'Received: {resp_msg.replace(SOH, "|")}')

def main():
    mode = input('Run as (s)erver or (c)lient? ').strip().lower()
    if mode == 's':
        run_server()
    elif mode == 'c':
        run_client()
    else:
        print('Invalid mode. Use "s" for server or "c" for client.')

if __name__ == '__main__':
    main() 