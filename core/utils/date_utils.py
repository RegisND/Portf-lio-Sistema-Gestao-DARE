from datetime import date, timedelta

# Funções auxiliares para calcular feriados (necessárias para a função principal)
def get_easter_sunday(year):
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)

def get_dynamic_holidays(year):
    easter = get_easter_sunday(year)
    carnival = easter - timedelta(days=47)
    good_friday = easter - timedelta(days=2)
    corpus_christi = easter + timedelta(days=60)
    return {carnival, good_friday, corpus_christi}

def get_fixed_holidays(year):
    return {
        date(year, 1, 1),   # Confraternização Universal
        date(year, 4, 21),  # Tiradentes
        date(year, 5, 1),   # Dia do Trabalho
        date(year, 7, 9),   # Revolução Constitucionalista (SP)
        date(year, 9, 7),   # Independência do Brasil
        date(year, 10, 12), # Nossa Senhora Aparecida
        date(year, 11, 2),  # Finados
        date(year, 11, 15), # Proclamação da República
        date(year, 11, 20), # Consciência Negra
        date(year, 12, 25), # Natal
    }

# --- Função Principal ---
def get_previous_working_day(current_date=None):
    """
    Retorna o último dia útil, ignorando sábados, domingos e feriados.
    """
    if current_date is None:
        current_date = date.today()

    year = current_date.year
    holidays = get_fixed_holidays(year).union(get_dynamic_holidays(year))

    previous_day = current_date - timedelta(days=1)

    while previous_day.weekday() >= 5 or previous_day in holidays: # 5 é Sábado, 6 é Domingo
        previous_day -= timedelta(days=1)
        # Recalcula feriados se o ano mudar
        if previous_day.year != year:
            year = previous_day.year
            holidays = get_fixed_holidays(year).union(get_dynamic_holidays(year))

    return previous_day