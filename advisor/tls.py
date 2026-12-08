def use_system_certs():
    """Windows sertifika deposunu kullanır (güvenlik yazılımı sertifikaları için)."""
    try:
        import truststore
        truststore.inject_into_ssl()
        return True
    except ImportError:
        return False
