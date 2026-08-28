#pragma once

// Connects to unlock_service.py's named pipe and returns whether the
// administrator has been continuously recognized for long enough to auto sign
// in. Fails closed (returns false) on any error - pipe not present, service
// not running, timeout, etc.
bool QueryFaceRecognized();
