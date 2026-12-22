#pragma once
#include <atomic>
#include <functional>

namespace orbit {
// Deliver unique tickets to a consumer. A receipt must identify the original ticket.
using Receipt = std::function<unsigned(unsigned)>;
unsigned exerciseMailbox(const std::atomic<bool>& stop, bool cancelProducer, Receipt receive);
}
