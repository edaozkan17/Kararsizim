def percentages(counts):
    total = sum(counts)
    if not total:
        return [0] * len(counts)
    result = [round(count * 100 / total) for count in counts]
    # Yuvarlama farkı en çok oy alan seçeneğe yazılır; toplam her zaman 100 kalır.
    result[counts.index(max(counts))] += 100 - sum(result)
    return result


def badge(percents, total):
    if not total:
        return "İlk oyu sen ver"
    first, second = sorted(percents, reverse=True)[:2]
    if first - second <= 5:
        return "Kalabalık da kararsız"
    if first - second <= 20:
        return "Az farkla önde"
    return "Karar net"


def attach_results(polls, user, voted_ids):
    """Şablonların sorgu veya hesap yapmaması için sonuçları anketlerin üstüne yazar."""
    for poll in polls:
        options = list(poll.options.all())
        total = sum(option.vote_count for option in options)
        poll.reveal = not poll.is_open or poll.author_id == user.pk or poll.pk in voted_ids
        percents = percentages([option.vote_count for option in options])
        # Gizliyken yüzdeler şablona hiç ulaşmaz.
        poll.voted = poll.pk in voted_ids
        poll.total = total
        poll.rows = [
            {
                "id": option.pk,
                "text": option.text,
                "position": option.position,
                "count": option.vote_count if poll.reveal else None,
                "percent": percent if poll.reveal else None,
            }
            for option, percent in zip(options, percents)
        ]
        poll.badge = badge(percents, total) if poll.reveal or not total else None
    return polls
