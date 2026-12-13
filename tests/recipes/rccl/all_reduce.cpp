// SPDX-License-Identifier: Apache-2.0
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <hip/hip_runtime_api.h>
#include <rccl/rccl.h>

#define CHECK(call) do {                                       \
    auto status = (call);                                      \
    if (status != 0) {                                         \
        std::fprintf(stderr, "%s failed (%d)\n", #call, status); \
        return 1;                                              \
    }                                                          \
} while (0)

int main(int argc, char **argv)
{
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    if (argc != 2 && argc != 3) {
        return 1;
    }
    const int ranks = std::atoi(argv[1]);
    const bool local = argc == 2;
    const int first = local ? 0 : std::atoi(argv[2]);
    const int count = local ? ranks : 1;
    if (ranks < 2 || first < 0 || first >= ranks) {
        return 1;
    }

    std::vector<ncclComm_t> comms(count);
    if (local) {
        int visible;
        CHECK(hipGetDeviceCount(&visible));
        if (visible != count) {
            std::printf("Expected %d GPUs, HIP found %d\n", count, visible);
            return 1;
        }
        std::printf("RCCL AllReduce on %d local GPUs\n", count);
        CHECK(ncclCommInitAll(comms.data(), count, nullptr));
    } else {
        ncclUniqueId id;
        CHECK(hipSetDevice(0));
        CHECK(ncclGetUniqueId(&id));
        CHECK(ncclCommInitRank(&comms[0], ranks, id, first));
    }

    std::vector<void *> data(count);
    for (int i = 0; i < count; ++i) {
        int value = first + i + 1;
        CHECK(hipSetDevice(i));
        CHECK(hipMalloc(&data[i], sizeof(value)));
        CHECK(hipMemcpy(data[i], &value, sizeof(value), hipMemcpyHostToDevice));
    }
    CHECK(ncclGroupStart());
    for (int i = 0; i < count; ++i) {
        CHECK(hipSetDevice(i));
        CHECK(ncclAllReduce(data[i], data[i], 1, ncclInt, ncclSum,
                            comms[i], nullptr));
    }
    CHECK(ncclGroupEnd());

    const int expected = ranks * (ranks + 1) / 2;
    for (int i = 0; i < count; ++i) {
        int value;
        CHECK(hipSetDevice(i));
        CHECK(hipDeviceSynchronize());
        CHECK(hipMemcpy(&value, data[i], sizeof(value), hipMemcpyDeviceToHost));
        CHECK(hipFree(data[i]));
        CHECK(ncclCommDestroy(comms[i]));
        std::printf("rank %d sum = %d\n", first + i, value);
        if (value != expected) {
            return 1;
        }
    }
    if (local) {
        std::printf("[PASS] RCCL AllReduce (%d GPUs, sum %d)\n",
                    count, expected);
    }
    return 0;
}
