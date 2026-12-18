from kafka import KafkaConsumer
from kafka import TopicPartition
from kafka import OffsetAndMetadata

import time
import threading


def __commit_offsets(query, consumer):
    if query is None:
        return
    # Read lastProgress once: it is a live view of the running query and can
    # change (or disappear, e.g. around a restart) between two reads.
    last_progress = query.lastProgress
    if last_progress is None:
        return
    for offsets in last_progress.get('sources') or []:
        end_offsets = offsets.get('endOffset')
        # Only Kafka sources report endOffset as {topic: {partition: offset}};
        # anything else (None, a plain number, a string) cannot be committed.
        if not isinstance(end_offsets, dict):
            continue
        for topic in end_offsets.keys():
            partitions = end_offsets[topic]
            if not isinstance(partitions, dict):
                continue
            for partition in partitions.keys():
                offset = partitions[partition]
                topic_partition = TopicPartition(topic, int(partition))
                consumer.assign([topic_partition])
                consumer.commit(
                    {topic_partition: OffsetAndMetadata(offset, None)})


def start_commiter(query, bootstrap_servers, group_id, sleep_time=5, **kwargs):
    options = {
        "auto_offset_reset": "earliest",
        "bootstrap_servers": bootstrap_servers,
        "group_id": group_id,
        "api_version": "2.4.0",
        **kwargs
    }

    consumer = KafkaConsumer(**options)

    if query is None or not query.isActive:
        check_count = 0
        while check_count < 5 and (query is None or not query.isActive):
            time.sleep(5)
            check_count += 1
        # The query never showed up: there is nothing to commit from, so
        # exit instead of crashing the thread on `query.lastProgress`.
        if query is None:
            return

    while True:
        __commit_offsets(query, consumer)
        if not query.isActive:
            break
        time.sleep(sleep_time)

def start_commiter_thread(query,  bootstrap_servers, group_id, sleep_time=5, **kwargs):
    thread = threading.Thread(target=start_commiter, kwargs={
                              "query": query,
                              "bootstrap_servers": bootstrap_servers,
                              "group_id": group_id,
                              "sleep_time": sleep_time,
                              **kwargs
                              })
    thread.start()
    return thread
