# Computer Networks — Semester Notes

## OSI and TCP/IP models

The OSI model has seven layers: Physical, Data Link, Network, Transport, Session, Presentation, and Application. The TCP/IP model is usually described with four layers: Network Access, Internet, Transport, and Application.

Each layer provides services to the layer above it. Encapsulation adds a header at each layer as data moves down the stack. Decapsulation removes headers as data moves up the receiving stack.

## TCP vs UDP

TCP is connection-oriented, reliable, ordered, and flow-controlled. It uses acknowledgements, sequence numbers, retransmission, and congestion control. UDP is connectionless and does not guarantee delivery, ordering, or duplicate suppression. UDP has lower overhead, which makes it suitable for real-time voice, video, and DNS queries.

TCP establishes a connection with a three-way handshake:

1. Client sends SYN with an initial sequence number.
2. Server replies with SYN-ACK, acknowledging the client sequence and sending its own.
3. Client sends ACK.

Connection teardown normally uses FIN and ACK exchanges in both directions.

## Flow control and congestion control

Flow control prevents a fast sender from overwhelming a slow receiver; TCP uses a receive window. Congestion control protects the network. Classic TCP congestion control uses slow start, congestion avoidance, fast retransmit, and fast recovery. Modern algorithms include CUBIC and BBR.

## IP addressing and subnetting

IPv4 addresses are 32 bits long. A subnet mask separates the network portion from the host portion. For example, `192.168.1.0/24` has 24 network bits and 8 host bits, giving 254 usable host addresses after reserving the network and broadcast addresses.

CIDR notation is written as an address followed by a prefix length. To subnet, borrow bits from the host portion. Borrowing `n` bits creates `2^n` subnets. The number of usable hosts per subnet is `2^h - 2`, where `h` is the number of remaining host bits.

Private IPv4 ranges are `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16`. NAT translates private addresses to a public address.

## DNS

DNS resolves human-readable domain names to IP addresses. The resolution process can involve a recursive resolver, root name servers, top-level domain servers, and authoritative name servers. Common record types include A (IPv4), AAAA (IPv6), CNAME (alias), MX (mail), and TXT.

DNS primarily uses UDP port 53 for queries. It falls back to TCP for large responses or zone transfers.

## HTTP and HTTPS

HTTP is a request-response application protocol. Common methods are GET, POST, PUT, PATCH, and DELETE. Status codes are grouped into 1xx informational, 2xx success, 3xx redirection, 4xx client error, and 5xx server error.

HTTP/1.1 supports persistent connections. HTTP/2 introduces multiplexed streams over one connection and header compression. HTTP/3 runs over QUIC, which uses UDP and provides integrated TLS.

HTTPS is HTTP over TLS. TLS provides confidentiality, integrity, and authentication. The TLS handshake negotiates cryptographic parameters and establishes session keys. Certificates bind a public key to a domain and are validated through a chain of trust.

## ARP and routing

ARP maps an IPv4 address to a MAC address on a local network. A host broadcasts an ARP request and receives a unicast reply, then caches the mapping.

Routers forward packets between networks using routing tables. Distance-vector protocols such as RIP share reachability information with neighbours. Link-state protocols such as OSPF flood topology information and compute shortest paths. BGP is the inter-domain routing protocol used between autonomous systems.